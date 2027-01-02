"""Runs the GMP <-> DMS System Backend integration test against LOCAL working copies only.

    python integration/run_dms_integration.py --dms-dir <DMS>/backend --ml-dir <ML repo> --out <folder outside repos>

1. Checks the paths: this GMP Backend (the folder of this file), the DMS backend/ folder (must contain the GMP
   patient-data endpoint and its own .venv), the ML repository (dms_ml).
2. Generates a random, test-only service secret (never written to disk) and passes it through the process environment
   to both sides: DMS_GMP_SERVICE_SECRET (GMP) and GMP_SERVICE_SECRET (DMS). No .env file is created or changed.
3. Starts the DMS test instance (integration/dms_test_server.py) with the DMS .venv - REAL DMS code, in-memory store,
   test tokens, no Firebase, 127.0.0.1 only - and waits until it is ready.
4. Runs tests/test_gmp_dms_integration.py and tests/test_gmp_cross_backend_scenarios.py (REAL GMP app and REAL
   SystemBackendClient -> the DMS instance over HTTP). With FIRESTORE_EMULATOR_HOST set, the second file stores GMP's
   plans in that local emulator instead of SQLite.
5. With --dashboard or --patient-app: also starts integration/gmp_test_server.py (the REAL GMP app over HTTP, connected
   to the DMS instance, with a synthetic release and test tokens).
   --dashboard <DMS doctor_dashboard folder>    the Critical Glucose Hold page in a real Edge / Chrome
        (Doctor_Hold_Dashboard/browser_tests; needs Node 22 or newer; works on a temporary copy of the dashboard).
   --patient-app <DMS patient_interface folder>  the app's GMP Dart tests including every end-to-end test, and
        integration/gmp_live_screens_test.dart: the app's real clients and screens over HTTP, on a temporary copy
        (Patient_App/check_integration.py; needs Flutter). integration/gmp_rate_limit_live_test.dart uses a second GMP server
        with the default request limits; every other test server runs with the limits off.
        integration/gmp_food_preferences_live_test.dart uses a third one, with the food preferences switched on and
        the project's own Arabic names.
   --device <adb serial>, with --patient-app: instead of those tests, the WHOLE app is installed on that Android device or
        virtual device and used there against both servers (integration/gmp_device_test.dart). A virtual device is not a
        physical phone, and the sign-in is a test sign-in.
   --manual, with --patient-app and --device: no test. The whole app is installed on that phone and stays open for you
        (integration/gmp_manual_app.dart), with its own synthetic patients and a SYNTHETIC release that treats all candidate
        foods as approved, until you press Enter or Ctrl+C, or the cable is pulled out. Then the servers stop, and the
        app and its adb reverse rules are removed.
   --skip-scenarios leaves out step 4.
6. Stops every server it started (always). Exit code = the first failing run's.
Logs and the latency report go to --out (keep it outside the repositories).
"""
from __future__ import annotations

import argparse
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

GMP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GMP_DIR / "integration"))

import scenario_data  # noqa: E402


def sign_in_text() -> str:
    people = "\n".join(f"  {uid}@example.test   {what}" for uid, (_, what) in scenario_data.MANUAL_PATIENTS.items())
    return f"Sign in with (synthetic patients):\n{people}\n  password: {scenario_data.TEST_PASSWORD}"


def wait_through_ctrl_c(proc) -> int:
    """Ctrl+C reaches the other program as well, which then cleans up the phone. It must not be stopped before that."""
    while True:
        try:
            return proc.wait()
        except KeyboardInterrupt:
            continue


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dms-dir", required=True)
    ap.add_argument("--ml-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slow-seconds", default="6")
    ap.add_argument("--patient-app")
    ap.add_argument("--dashboard")
    ap.add_argument("--device")
    ap.add_argument("--manual", action="store_true")
    ap.add_argument("--skip-scenarios", action="store_true")
    a = ap.parse_args()
    if a.device and not a.patient_app:
        ap.error("--device needs --patient-app")
    if a.manual and (not a.device or a.dashboard):
        ap.error("--manual needs --patient-app and --device, and no --dashboard")
    dms, ml, out = Path(a.dms_dir).resolve(), Path(a.ml_dir).resolve(), Path(a.out).resolve()
    python_dms = dms / ".venv" / "Scripts" / "python.exe"
    if not python_dms.is_file():
        python_dms = dms / ".venv" / "bin" / "python"
    checks = {
        "DMS GMP endpoint": dms / "app" / "api" / "v1" / "gmp_data.py",
        "DMS virtual environment": python_dms,
        "ML meal-plan engine": ml / "dms_ml" / "meal_plan" / "generator.py",
        "GMP System Backend client": GMP_DIR / "app" / "gmp" / "meal_plans" / "data_source.py",
    }
    for what, p in checks.items():
        if not p.is_file():
            print(f"REFUSED: {what} not found at {p}")
            return 2
    for repo in (dms, ml, GMP_DIR):
        if out.is_relative_to(repo):
            print(f"REFUSED: --out must be outside the repositories ({out} is inside {repo})")
            return 2
    out.mkdir(parents=True, exist_ok=True)

    secret = secrets.token_urlsafe(48)                     # test-only, lives only in these processes
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    dms_env = {**os.environ, "GMP_SERVICE_SECRET": secret, "DMS_GMP_INTEGRATION_TEST": "1",
               "DMS_IT_SLOW_SECONDS": a.slow_seconds, "PYTHONDONTWRITEBYTECODE": "1"}
    procs, logs = [], []

    def start(name, command, env, ready_url, cwd):
        """Start one local test server and wait until it answers. -> its log text, or None when it did not start."""
        path = out / f"{name}.log"
        logs.append(open(path, "w", encoding="utf-8"))
        proc = subprocess.Popen(command, cwd=str(cwd), env=env, stdout=logs[-1], stderr=subprocess.STDOUT)
        procs.append(proc)
        for _ in range(240):                               # the DMS app imports take a while
            if proc.poll() is not None:
                print(f"{name} exited early (code {proc.returncode}); see {path}")
                return None
            try:
                urllib.request.urlopen(ready_url, timeout=1)
                return path.read_text(encoding="utf-8")
            except (urllib.error.URLError, OSError):
                time.sleep(0.5)
        print(f"{name} did not become ready; see {path}")
        return None

    try:
        banner = start("dms_test_instance",
                       [str(python_dms), "-B", str(GMP_DIR / "integration" / "dms_test_server.py"),
                        "--dms-dir", str(dms), "--port", str(port),
                        *(["--manual-patients"] if a.manual else [])], dms_env, f"{url}/health", dms)
        if banner is None:
            return 2
        if f"dms_dir={dms}" not in banner:
            print("REFUSED: the DMS test instance did not report the expected DMS folder")
            return 2
        gmp_env = {**os.environ, "DMS_INTEGRATION_URL": url, "DMS_GMP_SERVICE_SECRET": secret,
                   "DMS_INTEGRATION_EXPECTED_DMS_DIR": str(dms), "DMS_INTEGRATION_EXPECTED_ML_DIR": str(ml),
                   "DMS_INTEGRATION_REPORT": str(out / "latency_report.json"), "PYTHONPATH": str(ml),
                   "PYTHONDONTWRITEBYTECODE": "1"}
        gmp_env.pop("DMS_SYSTEM_BACKEND_URL", None)
        for name in ("CATALOGUE", "TEMPLATE_REGISTRY", "POLICY"):   # production engine config exactly as in production
            gmp_env.pop(f"DMS_GMP_{name}_PATH", None)
            gmp_env.pop(f"DMS_GMP_{name}_SHA256", None)
        code = 0
        if not (a.skip_scenarios or a.manual):
            code = subprocess.run([sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", "-v",
                                   "tests/test_gmp_dms_integration.py", "tests/test_gmp_cross_backend_scenarios.py"],
                                  cwd=str(GMP_DIR), env=gmp_env).returncode
        if not (a.dashboard or a.patient_app):
            return code

        gmp_port, demo_port = free_port(), free_port()
        gmp_url, demo_url = f"http://127.0.0.1:{gmp_port}", f"http://127.0.0.1:{demo_port}"
        server_env = {**gmp_env, "DMS_GMP_INTEGRATION_TEST": "1", "DMS_SYSTEM_BACKEND_URL": url,
                      "DMS_GMP_RATE_LIMITS": "off", "TEMP": str(out), "TMP": str(out), "TMPDIR": str(out)}
        if start("gmp_test_instance", [sys.executable, "-B", str(GMP_DIR / "integration" / "gmp_test_server.py"),
                                       "--port", str(gmp_port), *(["--manual"] if a.manual else [])], server_env, f"{gmp_url}/health", GMP_DIR) is None:
            return 2
        if a.dashboard:
            env = {**os.environ, "HOLD_DASHBOARD_DIR": str(Path(a.dashboard).resolve()), "HOLD_DMS_URL": url,
                   "HOLD_GMP_URL": gmp_url, "HOLD_OUT": str(out / "browser")}
            tests = GMP_DIR.parent / "Doctor_Hold_Dashboard" / "browser_tests" / "hold-page.browser.mjs"
            code = subprocess.run(["node", "--test", "--test-reporter=spec", str(tests)], env=env).returncode or code
        check_app = [sys.executable, "-B", str(GMP_DIR.parent / "Patient_App" / "check_integration.py"),
                     "--app", a.patient_app]
        if a.manual:
            app = subprocess.Popen([*check_app, "--device", a.device, "--manual"],
                                   env={**os.environ, "PI_E2E_URL": f"{url}/api/v1", "GMP_E2E_URL": gmp_url,
                                        "DMS_GMP_INTEGRATION_TEST": "1", "GMP_MANUAL_SIGN_IN": sign_in_text()})
            code = wait_through_ctrl_c(app)
        elif a.device:
            code = subprocess.run([*check_app, "--device", a.device],
                                  env={**os.environ, "PI_E2E_URL": f"{url}/api/v1", "GMP_E2E_URL": gmp_url}
                                  ).returncode or code
        elif a.patient_app:
            demo_db = out / f"demo_{demo_port}.sqlite"               # a new file: the demo tests expect no earlier plan
            if start("gmp_demo", [sys.executable, "-B", str(GMP_DIR / "demo" / "gmp_demo.py"), "--demo-dir",
                                  str(ml / "data" / "gmp_demo"), "--db", str(demo_db), "--port", str(demo_port)],
                     {**gmp_env, "DMS_GMP_DEMO_MODE": "1", "DMS_GMP_RATE_LIMITS": "off"}, f"{demo_url}/health",
                     GMP_DIR) is None:
                return 2
            limits_port = free_port()                                # its own server: the default limits must apply
            limits_url = f"http://127.0.0.1:{limits_port}"
            limits_env = {k: v for k, v in server_env.items() if k != "DMS_GMP_RATE_LIMITS"}
            if start("gmp_limits_instance", [sys.executable, "-B", str(GMP_DIR / "integration" / "gmp_test_server.py"),
                                             "--port", str(limits_port)], limits_env, f"{limits_url}/health",
                     GMP_DIR) is None:
                return 2
            likes_port = free_port()                                 # its own server: the function is off everywhere else
            likes_url = f"http://127.0.0.1:{likes_port}"
            if start("gmp_preferences_instance",
                     [sys.executable, "-B", str(GMP_DIR / "integration" / "gmp_test_server.py"), "--project-names",
                      "--port", str(likes_port)], {**server_env, "DMS_GMP_FOOD_PREFERENCES": "on"},
                     f"{likes_url}/health", GMP_DIR) is None:
                return 2
            dart = subprocess.run([*check_app, "--test",
                                   "--extra-test", str(GMP_DIR / "integration" / "gmp_live_screens_test.dart"),
                                   "--extra-test", str(GMP_DIR / "integration" / "gmp_rate_limit_live_test.dart"),
                                   "--extra-test", str(GMP_DIR / "integration" / "gmp_food_preferences_live_test.dart")],
                                  env={**os.environ, "PI_E2E_URL": f"{url}/api/v1", "GMP_E2E_URL": gmp_url,
                                       "GMP_DEMO_E2E_URL": demo_url, "GMP_LIMITS_E2E_URL": limits_url,
                                       "GMP_PREFERENCES_E2E_URL": likes_url})
            code = code or dart.returncode
        return code
    except KeyboardInterrupt:
        if not a.manual:
            raise
        return 1
    finally:
        if a.manual:
            signal.signal(signal.SIGINT, signal.SIG_IGN)     # a second Ctrl+C must not interrupt the clean-up
        for proc in reversed(procs):
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
        for log in logs:
            log.close()
        if a.manual:
            print("The test servers are stopped.", flush=True)


if __name__ == "__main__":
    sys.exit(main())
