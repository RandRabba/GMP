"""Check GMP's Flutter files against the full patient app (DMS `patient_interface/`), without changing that app.

    python Patient_App/check_integration.py                  compare the two copies
    python Patient_App/check_integration.py --analyze        ... and run the Dart analyzer
    python Patient_App/check_integration.py --analyze --test ... and run the GMP widget tests
    python Patient_App/check_integration.py --device <adb serial>   the WHOLE app on an Android (virtual) device (see below)
    python Patient_App/check_integration.py --device <adb serial> --manual   the same app, for using it by hand
    python Patient_App/check_integration.py --editor         let VS Code resolve Backend/integration/*.dart (see below)

--analyze and --test work on a temporary copy of the app with GMP's files placed on top, so an error in GMP's copy is
reported even when the app still holds an older version. `flutter pub get` is never run: the app must already have
its packages (`.dart_tool/package_config.json`). --analyze also covers GMP's Dart files in Backend/integration.

--editor writes Backend/integration/.dart_tool/package_config.json (ignored by Git; paths of this computer): the app's
own package list with absolute paths. The tests there belong to the app package, not to a package of their own, so
without this file the editor reports every import as missing. Repeat it after the app's packages change.

--device is used by Backend/integration/run_dms_integration.py, which starts the two backends first. It builds the app's
temporary copy for Android with made-up Firebase settings (no Firebase project is contacted), installs it on that device
and runs Backend/integration/gmp_device_test.dart there. `adb reverse` lets the device reach the two local servers and
is removed afterwards. Only packages and build tools that are already on this computer are used.

--manual, with --device: runs no test. It installs Backend/integration/gmp_manual_app.dart, opens it and waits for Enter,
Ctrl+C or a pulled cable; then it removes what it put on the phone. It stops before installing when an app with the same package
name is already there, and refuses every server that is not on 127.0.0.1.

Files that DMS does not contain yet are listed in not_in_dms_yet.json. They are analyzed and tested like all others and
reported as NOT IN DMS, never as matching. Every difference that is not listed there fails, and so does an entry of the
list that is no longer true (merged, or the DMS version is another one than the change was made for).

App location: --app, else the DMS_PATIENT_APP variable, else ../DMS-Backend/patient_interface next to the GMP folder.
Exit code: 0 all requested checks passed, 1 a difference or a failed check, 2 the check could not run.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import url2pathname

HERE = Path(__file__).resolve().parent
DEFAULT_APP = HERE.parent.parent / "DMS-Backend" / "patient_interface"
SCHEMA = Path("backend/app/schemas/patient_info.py")         # beside the app; a GMP contract test reads it
LIVE_TEST = HERE.parent / "Backend" / "integration" / "gmp_live_screens_test.dart"      # run by run_dms_integration.py
LIMITS_TEST = LIVE_TEST.with_name("gmp_rate_limit_live_test.dart")                       # the same
PREFERENCES_TEST = LIVE_TEST.with_name("gmp_food_preferences_live_test.dart")            # the same
DEVICE_TEST = LIVE_TEST.with_name("gmp_device_test.dart")
MANUAL_APP = LIVE_TEST.with_name("gmp_manual_app.dart")
TEST_SESSION = LIVE_TEST.with_name("gmp_test_session.dart")                              # used by these two
# The app's end-to-end tests ask for a plan in this time zone, but with the computer's date. While the two dates differ
# GMP rightly refuses ("must start today"), so these tests run with this zone's clock. The POSIX form (3 hours ahead of UTC)
# works on Linux and Windows; the name "Asia/Bahrain" would be read as UTC on Windows.
E2E_TZ = "AST-3"
NOT_IN_DMS = HERE / "not_in_dms_yet.json"
APP_PARTS = ("lib", "test", "assets", "pubspec.yaml", "pubspec.lock", "analysis_options.yaml")


def gmp_files() -> list[Path]:
    return sorted(p.relative_to(HERE) for d in ("lib", "test") for p in (HERE / d).rglob("*.dart"))


def content(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")          # line endings may differ between checkouts


def not_in_dms_yet() -> tuple[set[str], dict[str, str]]:
    listed = json.loads(NOT_IN_DMS.read_text(encoding="utf-8"))
    return set(listed["new"]), listed["changed"]


def compare(app: Path, files: list[Path]) -> bool:
    problems, waiting = [], []
    new, changed = not_in_dms_yet()
    for f in files:
        name = f.as_posix()
        if not (app / f).is_file():
            if name in new:
                waiting.append(f"new: {name}")
            else:
                problems.append(f"missing in the app: {name}")
        elif content(HERE / f) == content(app / f):
            if name in new or name in changed:
                problems.append(f"already in the app, remove it from {NOT_IN_DMS.name}: {name}")
        elif hashlib.sha256(content(app / f)).hexdigest() == changed.get(name):
            waiting.append(f"changed: {name}")
        else:
            problems.append(f"different: {name}")
    problems += [f"listed in {NOT_IN_DMS.name}, but not a GMP file: {name}"
                 for name in sorted((new | set(changed)) - {f.as_posix() for f in files})]
    for d in ("lib", "test"):
        for p in sorted((app / d).glob("gmp_*.dart")):
            if p.relative_to(app) not in files:
                problems.append(f"only in the app: {p.relative_to(app).as_posix()}")
    if waiting:
        print(f"compare: {len(waiting)} of {len(files)} GMP files are NOT IN DMS yet (not merged; tested here in a copy of the app):")
        print("\n".join(f"  {x}" for x in waiting))
    print("\n".join(problems) or (f"compare: the other {len(files) - len(waiting)} GMP files match the app" if waiting
                                  else f"compare: all {len(files)} GMP files match the app"))
    return not problems


def build_copy(app: Path, files: list[Path], target: Path) -> None:
    for name in APP_PARTS:
        src = app / name
        if src.is_dir():
            shutil.copytree(src, target / name)
        elif src.is_file():
            shutil.copy2(src, target / name)
    (target / ".dart_tool").mkdir()
    for name in ("package_config.json", "package_graph.json"):
        if (app / ".dart_tool" / name).is_file():
            shutil.copy2(app / ".dart_tool" / name, target / ".dart_tool" / name)
    options = target / "lib" / "firebase_options.dart"        # git-ignored in the app; the example is enough here
    example = target / "lib" / "firebase_options.dart.example"
    if not options.exists() and example.exists():
        print("note: firebase_options.dart is absent; using the app's example file")
        shutil.copy2(example, options)
    for f in files:
        (target / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / f, target / f)


def application_id(app: Path) -> str:
    return re.search(r'applicationId = "([^"]+)"', (app / "android/app/build.gradle.kts").read_text("utf-8"))[1]


def prepare_device_copy(app: Path, target: Path, flutter: str) -> None:
    """The Android part of the app, made-up Firebase settings and Flutter's integration_test package."""
    keep_out = shutil.ignore_patterns(".gradle", "build", "google-services.json", "key.properties", "*.jks", "*.keystore",
                                      "local.properties")
    shutil.copytree(app / "android", target / "android", ignore=keep_out)
    app_id = application_id(target)
    (target / "android/app/google-services.json").write_text(json.dumps({
        "project_info": {"project_number": "000000000000", "project_id": "demo-gmp-local"},
        "client": [{"client_info": {"mobilesdk_app_id": "1:000000000000:android:0000000000000000",
                                    "android_client_info": {"package_name": app_id}},
                    "api_key": [{"current_key": "made-up-local-test-only"}], "services": {}}],
        "configuration_version": "1"}), encoding="utf-8")
    example = target / "lib" / "firebase_options.dart.example"
    if example.exists():                                       # never the project's own settings on the test device
        shutil.copy2(example, target / "lib" / "firebase_options.dart")
    properties = target / "android/gradle.properties"          # the app asks for 8 GB; a virtual device runs beside it
    text = re.sub(r"(?m)^org\.gradle\.jvmargs=.*$", "org.gradle.jvmargs=-Xmx1536m -XX:MaxMetaspaceSize=768m",
                  properties.read_text("utf-8"))
    properties.write_text(text + "\norg.gradle.workers.max=2\nkotlin.compiler.execution.strategy=in-process\n", "utf-8")
    add_device_test(target, flutter)


def add_device_test(target: Path, flutter: str) -> Path:
    """gmp_device_test.dart, gmp_manual_app.dart and Flutter's integration_test package, which the app does not use itself. Only its Dart part:
    the results travel over Flutter's own connection, and its Android part would need a download."""
    package = target.parent / "integration_test"
    source = Path(flutter).resolve().parents[1] / "packages" / "integration_test"
    shutil.copytree(source / "lib", package / "lib")
    spec = (source / "pubspec.yaml").read_text("utf-8")
    spec = re.sub(r"(?ms)^flutter:\n.*?(?=^\S|\Z)", "", spec)
    (package / "pubspec.yaml").write_text(re.sub(r"(?m)^resolution: workspace\n", "", spec), "utf-8")
    pubspec = target / "pubspec.yaml"
    pubspec.write_text(re.sub(r"(?m)^dev_dependencies:\r?\n",
                              "dev_dependencies:\n  integration_test:\n    path: ../integration_test\n",
                              pubspec.read_text("utf-8"), count=1), "utf-8")
    (target / "integration_test").mkdir()
    for file in (DEVICE_TEST, MANUAL_APP, TEST_SESSION):
        shutil.copy2(file, target / "integration_test" / file.name)
    return package


def list_package(config: dict, package: Path) -> None:
    config["packages"] = [p for p in config["packages"] if p["name"] != "integration_test"] + [
        {"name": "integration_test", "rootUri": package.as_uri(), "packageUri": "lib/", "languageVersion": "3.10"}]


def run_on_device(target: Path, flutter: str, adb: str, serial: str) -> bool:
    system, gmp = os.environ["PI_E2E_URL"], os.environ["GMP_E2E_URL"]
    ports = [f"tcp:{urlsplit(u).port}" for u in (system, gmp)]
    if subprocess.run([flutter, "pub", "get", "--offline"], cwd=target, stdout=subprocess.DEVNULL).returncode:
        print("cannot prepare the app: a package is missing on this computer")
        return False
    try:
        for port in ports:
            subprocess.run([adb, "-s", serial, "reverse", port, port], check=True, stdout=subprocess.DEVNULL)
        print(f"--- flutter test on device {serial}", flush=True)
        return subprocess.run([flutter, "test", "--no-pub", f"integration_test/{DEVICE_TEST.name}", "-d", serial,
                               f"--dart-define=BACKEND_URL={system}", f"--dart-define=GMP_BACKEND_URL={gmp}"],
                              cwd=target).returncode == 0
    finally:
        for port in ports:
            subprocess.run([adb, "-s", serial, "reverse", "--remove", port], capture_output=True)


def manual_problem() -> str | None:
    if os.environ.get("DMS_GMP_INTEGRATION_TEST") != "1":
        return "set DMS_GMP_INTEGRATION_TEST=1 (local integration test only)"
    for name in ("PI_E2E_URL", "GMP_E2E_URL"):
        url = urlsplit(os.environ.get(name, ""))
        if url.scheme != "http" or url.hostname != "127.0.0.1" or not url.port:
            return f"{name} must be a local test server on 127.0.0.1"
    return None


class PhoneError(Exception):
    pass


class Phone:
    """One phone over adb. The serial number is never printed."""

    def __init__(self, adb: str, serial: str):
        self.adb, self.serial = adb, serial

    def run(self, *args: str, timeout: int = 30) -> subprocess.CompletedProcess:
        apart = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)     # Ctrl+C must not stop adb during the clean-up
        try:
            return subprocess.run([self.adb, "-s", self.serial, *args], capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", stdin=subprocess.DEVNULL, timeout=timeout, creationflags=apart)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(args, 1, "", "no answer")

    def ask(self, *args: str, timeout: int = 30) -> str:
        done = self.run(*args, timeout=timeout)
        if done.returncode:
            raise PhoneError(f"the phone refused 'adb {' '.join(args[:2])}': "
                             f"{(done.stderr or done.stdout).replace(self.serial, '<phone>').strip()[-300:]}")
        return done.stdout

    def connected(self) -> bool:
        done = self.run("get-state", timeout=10)
        return done.returncode == 0 and done.stdout.strip() == "device"

    def has(self, app_id: str) -> bool:
        return f"package:{app_id}" in self.ask("shell", "pm", "list", "packages", app_id).split()


    def open(self, app_id: str) -> None:
        """Opens the app and waits until its window is the one in front; the first start can take a while."""
        start = ("-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER")
        found = self.ask("shell", "cmd", "package", "resolve-activity", "--brief", *start, app_id).split()
        page = next((x for x in found if x.startswith(f"{app_id}/")), None)
        if page is None:                                       # Android does not find a start page that is not named
            raise PhoneError("the app did not open: the phone does not know its start page")
        done = self.run("shell", "am", "start", *start, "-n", page)
        said = done.stdout + done.stderr
        front = ""
        for _ in range(30):
            time.sleep(2)
            front = " ".join(x.strip() for x in self.ask("shell", "dumpsys", "window").splitlines() if "mCurrentFocus" in x)
            if f"{app_id}/" in front:
                return
        raise PhoneError(f"the app did not open. Is the screen unlocked? adb said: {said.strip()[-300:]} In front: {front[-200:]}")


def wait_for_the_end(phone: Phone, ports: list[str], key_pressed: threading.Event, seconds: float = 2) -> bool:
    """-> True: Enter. False: the cable is out. A connection that is back at once gets its adb reverse rules again."""
    missed = 0
    while not key_pressed.wait(seconds):
        if not phone.connected():
            missed += 1
            if missed == 3:
                return False
        elif missed:
            missed = 0
            for port in ports:
                phone.run("reverse", port, port)
    return True


def listen_for_enter() -> threading.Event:
    pressed = threading.Event()
    try:                                                       # keys pressed while the app was built do not count
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getwch()
    except ImportError:
        pass

    def read():
        try:
            if os.read(0, 1024):                               # nothing = there is no keyboard: only Ctrl+C ends it
                pressed.set()
        except OSError:
            pass
    threading.Thread(target=read, daemon=True).start()
    return pressed


def run_by_hand(target: Path, flutter: str, phone: Phone, app_id: str) -> bool:
    """Install the app, open it, wait, and remove it again. True = it ended as the person wanted."""
    system, gmp = os.environ["PI_E2E_URL"], os.environ["GMP_E2E_URL"]
    ports = [f"tcp:{urlsplit(u).port}" for u in (system, gmp)]
    there = (f"STOPPED before installing: an app with the package name {app_id} is already on the phone. "
             "It was not changed. Remove it yourself if you do not need it, then start again.")
    installed, rules = False, []
    try:
        if phone.has(app_id):
            print(there)
            return False
        cpu = phone.ask("shell", "getprop", "ro.product.cpu.abi").strip()
        platform = {"arm64-v8a": "android-arm64", "armeabi-v7a": "android-arm", "x86_64": "android-x64"}.get(cpu)
        if platform is None:
            raise PhoneError(f"unknown processor type {cpu!r}")
        print("--- building the app; this takes a few minutes", flush=True)
        for command in (["pub", "get", "--offline"],
                        ["build", "apk", "--debug", "--no-pub", "--target-platform", platform,
                         "-t", f"integration_test/{MANUAL_APP.name}",
                         f"--dart-define=BACKEND_URL={system}", f"--dart-define=GMP_BACKEND_URL={gmp}"]):
            if subprocess.run([flutter, *command], cwd=target, stdin=subprocess.DEVNULL).returncode:
                print("cannot build the app; see the messages above")
                return False
        if phone.has(app_id):                                  # somebody may have installed it during the build
            print(there)
            return False
        for port in ports:
            phone.ask("reverse", port, port)
            rules.append(port)
        print("--- installing the app; the phone may ask you to allow it", flush=True)
        installed = True                                       # from here on it is ours, also when this is interrupted
        phone.ask("install", "-R", str(target / "build/app/outputs/flutter-apk/app-debug.apk"), timeout=300)
        phone.open(app_id)
        print(f"\n=== The app is open on the phone. TEST ONLY: synthetic patients, SYNTHETIC release, nothing is approved.\n"
              f"{os.environ.get('GMP_MANUAL_SIGN_IN', '')}\n"
              "=== To stop: press Enter here, or Ctrl+C. Do not close this window instead: the app would stay on the phone.\n",
              flush=True)
        if wait_for_the_end(phone, rules, listen_for_enter()):
            return True
        print("THE CABLE WAS PULLED OUT, or the phone stopped answering. The test servers are being stopped.", flush=True)
        return False
    except PhoneError as error:
        print(f"STOPPED: {error}" if phone.connected() else
              "STOPPED: THE PHONE IS NOT CONNECTED. Was the cable pulled out? Is USB debugging allowed?")
        return False
    except KeyboardInterrupt:
        return True
    finally:
        before = signal.signal(signal.SIGINT, signal.SIG_IGN)  # a second Ctrl+C must not interrupt the clean-up
        try:
            clean_phone(phone, app_id, installed, rules)
        finally:
            signal.signal(signal.SIGINT, before)


def clean_phone(phone: Phone, app_id: str, installed: bool, rules: list[str]) -> None:
    left = f"The test app ({app_id}) may still be on the phone: remove it there by hand."
    if not phone.connected():
        if installed:
            print(left)
        return
    for port in rules:
        phone.run("reverse", "--remove", port)
    if installed:
        try:
            if phone.has(app_id):
                phone.ask("uninstall", app_id, timeout=90)
            print("The test app and its adb reverse rules were removed from the phone." if not phone.has(app_id) else left, flush=True)
        except PhoneError as error:
            print(f"{left} ({error})")


def find_adb() -> str | None:
    homes = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"),
             os.path.join(os.environ.get("LOCALAPPDATA", ""), "Android", "Sdk")]
    return shutil.which("adb") or next(filter(None, (shutil.which("adb", path=os.path.join(h, "platform-tools"))
                                                     for h in homes if h)), None)


def write_editor_config(app: Path) -> Path:
    source = app / ".dart_tool" / "package_config.json"
    config = json.loads(source.read_text(encoding="utf-8"))
    for package in config["packages"]:                         # relative to the file they came from
        package["rootUri"] = urljoin(source.as_uri(), package["rootUri"])
    if "flutterRoot" in config:                                # the Flutter SDK the app's packages were fetched with
        sdk = Path(url2pathname(urlsplit(config["flutterRoot"]).path))
        list_package(config, sdk / "packages" / "integration_test")
    else:
        print("note: the app's package list does not name its Flutter SDK; gmp_device_test.dart will not resolve")
    target = LIVE_TEST.parent / ".dart_tool" / "package_config.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return target


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--app", type=Path, default=Path(os.environ.get("DMS_PATIENT_APP") or DEFAULT_APP))
    ap.add_argument("--analyze", action="store_true", help="run the Dart analyzer")
    ap.add_argument("--test", action="store_true", help="run the GMP widget tests")
    ap.add_argument("--editor", action="store_true", help="let the editor resolve Backend/integration/*.dart")
    ap.add_argument("--extra-test", type=Path, action="append", default=[],
                    help="also run this Dart test, which is not one of the app's files (with --test)")
    ap.add_argument("--device", metavar="SERIAL", help="run the whole app on this Android device (see above)")
    ap.add_argument("--manual", action="store_true", help="with --device: use the app by hand (see above)")
    args = ap.parse_args()
    if args.manual and (args.test or args.analyze or not args.device):
        ap.error("--manual needs --device, and runs no test")
    if args.manual and (problem := manual_problem()):
        print(f"REFUSED: {problem}")
        return 2
    app = args.app.resolve()
    if not (app / "pubspec.yaml").is_file():
        print(f"cannot check: no Flutter app at {app} (use --app)")
        return 2
    files = gmp_files()
    ok = compare(app, files)
    if args.editor:
        if not (app / ".dart_tool" / "package_config.json").is_file():
            print("cannot set up the editor: the app's packages have not been fetched yet")
            return 2
        print(f"editor: wrote {write_editor_config(app)}")
    if not (args.analyze or args.test or args.device):
        return 0 if ok else 1
    flutter = shutil.which("flutter")
    if flutter is None or not (app / ".dart_tool" / "package_config.json").is_file():
        print("cannot check: Flutter is not on PATH, or the app's packages have not been fetched yet")
        return 2
    adb = find_adb()
    if args.device and not (adb and os.environ.get("PI_E2E_URL") and os.environ.get("GMP_E2E_URL")):
        print("cannot run on a device: adb was not found, or the servers are missing (use run_dms_integration.py)")
        return 2
    with tempfile.TemporaryDirectory(prefix="gmp_app_check_", ignore_cleanup_errors=True) as tmp:
        target = Path(tmp).resolve() / app.name               # same layout as the DMS repository
        target.mkdir()
        build_copy(app, files, target)
        if (app.parent / SCHEMA).is_file():
            (target.parent / SCHEMA).parent.mkdir(parents=True)
            shutil.copy2(app.parent / SCHEMA, target.parent / SCHEMA)
        steps = []
        if args.analyze:
            for live_test in (LIVE_TEST, LIMITS_TEST, PREFERENCES_TEST):
                if live_test.is_file():
                    shutil.copy2(live_test, target / "test" / live_test.name)
            if not args.device:                                # else it is added below, with everything a device needs
                config_file = target / ".dart_tool" / "package_config.json"
                config = json.loads(config_file.read_text("utf-8"))
                list_package(config, add_device_test(target, flutter))
                config_file.write_text(json.dumps(config), "utf-8")
            steps.append([flutter, "analyze", "--no-pub"])
        if args.test:
            for extra in args.extra_test:
                shutil.copy2(extra, target / "test" / extra.name)
            tests = [f.as_posix() for f in files if f.parts[0] == "test"] + [f"test/{e.name}" for e in args.extra_test]
            # end-to-end files share one server and switch its failures on and off: one file at a time
            live = [t for t in tests if "e2e" in t] + tests[len(tests) - len(args.extra_test):]
            steps.append([flutter, "test", "--no-pub", *(t for t in tests if t not in live)])
            if live:
                steps.append([flutter, "test", "--no-pub", "--concurrency=1", *live])
        for cmd in steps:
            print(f"--- flutter {' '.join(cmd[1:3])}", flush=True)
            zone = {"TZ": E2E_TZ} if "--concurrency=1" in cmd else {}
            ok = subprocess.run(cmd, cwd=target, env={**os.environ, **zone}).returncode == 0 and ok
        if args.device:
            prepare_device_copy(app, target, flutter)
            ok = (run_by_hand(target, flutter, Phone(adb, args.device), application_id(target)) if args.manual
                  else run_on_device(target, flutter, adb, args.device)) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
