"""The phone used by hand: run_dms_integration.py --manual. No phone, build tool or server is used here; a small stand-in
answers for adb. What is checked: who is refused, what is removed at the end, and that the SYNTHETIC release with all foods
exists only in this mode."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

GMP_DIR = Path(__file__).resolve().parents[1]
INTEGRATION = GMP_DIR / "integration"
APP = "com.example.patient_interface"
LOCAL = {"DMS_GMP_INTEGRATION_TEST": "1", "PI_E2E_URL": "http://127.0.0.1:5001/api/v1", "GMP_E2E_URL": "http://127.0.0.1:5002"}


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def check(monkeypatch):
    for k, v in LOCAL.items():
        monkeypatch.setenv(k, v)
    return load(GMP_DIR.parent / "Patient_App" / "check_integration.py")


@pytest.fixture
def phone(check, monkeypatch, tmp_path):
    """-> a phone that remembers its apps and adb reverse rules, and run() = the whole manual step on it"""
    class Stub(check.Phone):
        def __init__(self):
            super().__init__("adb", "SECRET-SERIAL")
            self.apps, self.rules, self.calls, self.plugged, self.opens = {"com.example.other"}, {"tcp:9"}, [], True, True

        def run(self, *args, timeout=30):
            self.calls.append(args)
            done = lambda out="", code=0, err="": subprocess.CompletedProcess(args, code, out, err)     # noqa: E731
            if not self.plugged:
                return done(code=1, err="error: device 'SECRET-SERIAL' not found")
            match args:
                case ("get-state",):
                    return done("device\n")
                case ("shell", "pm", "list", "packages", wanted):
                    return done("".join(f"package:{a}\n" for a in self.apps if wanted in a))
                case ("shell", "getprop", _):
                    return done("arm64-v8a\n")
                case ("reverse", "--remove", port):
                    self.rules.discard(port)
                case ("reverse", port, _):
                    self.rules.add(port)
                case ("install", "-R", _):
                    self.apps.add(APP)
                case ("uninstall", app):
                    self.apps.discard(app)
                case ("shell", "cmd", "package", "resolve-activity", *_, app):
                    return done(f"priority=0 match=0x108000\n{app}/.MainActivity\n")
                case ("shell", "am", "start", *_):
                    return done("Starting: Intent\n" if self.opens else "Error: no activity\n")
                case ("shell", "dumpsys", "window"):
                    return done(f"  mCurrentFocus=Window{{1 u0 {APP if self.opens else 'com.example.other'}/.MainActivity}}\n")
            return done()

    p, built = Stub(), []
    enter = threading.Event()
    enter.set()
    p.built, p.code, p.during_build = built, 0, lambda: None

    def flutter(command, **_):
        built.append(command)
        p.during_build()
        return SimpleNamespace(returncode=p.code)
    monkeypatch.setattr(check, "subprocess", SimpleNamespace(
        run=flutter, DEVNULL=subprocess.DEVNULL, CompletedProcess=subprocess.CompletedProcess))
    monkeypatch.setattr(check, "time", SimpleNamespace(sleep=lambda _s: None))
    monkeypatch.setattr(check, "listen_for_enter", lambda: enter)
    p.start = lambda: check.run_by_hand(tmp_path, "flutter", p, APP)
    return p


def clean(p):
    return p.apps == {"com.example.other"} and p.rules == {"tcp:9"}


# ================================================================================================ who is refused
@pytest.mark.parametrize("change, said", [
    ({"DMS_GMP_INTEGRATION_TEST": None}, "DMS_GMP_INTEGRATION_TEST=1"), ({"DMS_GMP_INTEGRATION_TEST": "0"}, "DMS_GMP_INTEGRATION_TEST=1"),
    ({"PI_E2E_URL": "https://dms.example.test/api/v1"}, "PI_E2E_URL"), ({"PI_E2E_URL": None}, "PI_E2E_URL"),
    ({"PI_E2E_URL": "http://127.0.0.1.example.test:80/api"}, "PI_E2E_URL"), ({"PI_E2E_URL": "http://127.0.0.1@example.test:80"}, "PI_E2E_URL"),
    ({"GMP_E2E_URL": "http://192.168.1.5:8000"}, "GMP_E2E_URL")])
def test_the_app_step_refuses_other_servers_and_a_missing_test_setting(check, monkeypatch, capsys, change, said):
    for k, v in change.items():
        monkeypatch.delenv(k) if v is None else monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "argv", ["check_integration.py", "--device", "x", "--manual"])
    assert check.main() == 2
    out = capsys.readouterr().out
    assert out.startswith("REFUSED") and said in out


def test_the_local_servers_are_accepted(check):
    assert check.manual_problem() is None                     # otherwise the refusals above would prove nothing


@pytest.mark.parametrize("change, said", [({"DMS_SYSTEM_BACKEND_URL": "https://dms.example.test"}, "local DMS test instance"),
                                          ({"DMS_GMP_INTEGRATION_TEST": ""}, "DMS_GMP_INTEGRATION_TEST=1")])
def test_the_gmp_test_server_refuses_them_in_the_manual_mode_too(change, said):
    env = {**os.environ, "DMS_GMP_INTEGRATION_TEST": "1", "DMS_GMP_SERVICE_SECRET": "x" * 40,
           "DMS_SYSTEM_BACKEND_URL": "http://127.0.0.1:1", **change}
    done = subprocess.run([sys.executable, "-B", str(INTEGRATION / "gmp_test_server.py"), "--port", "1", "--manual"],
                          env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 2 and "REFUSED" in done.stdout and said in done.stdout


def test_the_dms_test_server_refuses_to_start_without_the_test_setting(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "DMS_GMP_INTEGRATION_TEST"}
    done = subprocess.run([sys.executable, "-B", str(INTEGRATION / "dms_test_server.py"), "--dms-dir", str(tmp_path), "--manual-patients"],
                          env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 2 and "DMS_GMP_INTEGRATION_TEST=1" in done.stdout


@pytest.mark.parametrize("extra", [[], ["--patient-app", "x"], ["--patient-app", "x", "--device", "y", "--dashboard", "z"]])
def test_the_option_needs_the_app_and_a_phone_and_nothing_else(monkeypatch, capsys, extra):
    monkeypatch.setattr(sys, "argv", ["run", "--dms-dir", "a", "--ml-dir", "b", "--out", "c", "--manual", *extra])
    with pytest.raises(SystemExit) as stop:
        load(INTEGRATION / "run_dms_integration.py").main()
    assert stop.value.code == 2 and "--manual needs" in capsys.readouterr().err


# ================================================================================================= on the phone
def test_the_app_is_installed_opened_and_removed_and_nothing_else_is_touched(phone, capsys, monkeypatch):
    monkeypatch.setenv("GMP_MANUAL_SIGN_IN", "the sign-in names")
    assert phone.start() and clean(phone)
    assert [c[-2:] for c in phone.calls if c[:3] == ("shell", "am", "start")] == [("-n", f"{APP}/.MainActivity")]
    assert ("reverse", "tcp:5001", "tcp:5001") in phone.calls and ("reverse", "tcp:5002", "tcp:5002") in phone.calls
    assert [c for c in phone.calls if c[0] == "uninstall"] == [("uninstall", APP)]
    assert "integration_test/gmp_manual_app.dart" in phone.built[-1] and "android-arm64" in phone.built[-1]
    said = capsys.readouterr().out
    assert "the sign-in names" in said and "SYNTHETIC" in said and "SECRET-SERIAL" not in said


@pytest.mark.parametrize("when", ["before", "during the build"])
def test_an_app_with_the_same_name_is_never_replaced_or_removed(phone, capsys, when):
    if when == "before":
        phone.apps.add(APP)
    else:
        phone.during_build = lambda: phone.apps.add(APP)
    assert not phone.start()
    assert APP in phone.apps and phone.rules == {"tcp:9"} and bool(phone.built) == (when != "before")
    assert not [c for c in phone.calls if c[0] in ("install", "uninstall", "reverse")]
    assert "STOPPED before installing" in capsys.readouterr().out


def test_a_phone_that_cannot_answer_about_its_apps_is_not_taken_for_an_empty_one(phone, capsys):
    phone.plugged = False
    assert not phone.start() and not phone.built
    said = capsys.readouterr().out
    assert "THE PHONE IS NOT CONNECTED" in said and "SECRET-SERIAL" not in said


def test_a_pulled_cable_is_said_clearly(phone, check, capsys, monkeypatch):
    real = check.wait_for_the_end

    def pulled(p, ports, _key):
        p.plugged = False
        return real(p, ports, threading.Event(), 0.001)
    monkeypatch.setattr(check, "wait_for_the_end", pulled)
    assert not phone.start()
    said = capsys.readouterr().out
    assert "THE CABLE WAS PULLED OUT" in said and "remove it there by hand" in said


def test_a_short_interruption_sets_the_lost_rules_again(phone, check):
    answers, key = iter([False, True]), threading.Event()

    def connected():
        try:
            return next(answers)
        except StopIteration:
            key.set()
            return True
    phone.connected = connected
    assert check.wait_for_the_end(phone, ["tcp:5001"], key, 0.001) and "tcp:5001" in phone.rules


@pytest.mark.parametrize("failure", ["build", "open", "ctrl-c"])
def test_whatever_fails_the_phone_is_left_as_it_was(phone, check, monkeypatch, failure):
    if failure == "build":
        phone.code = 1
    if failure == "open":
        phone.opens = False

    def interrupted(*_):
        raise KeyboardInterrupt
    if failure == "ctrl-c":
        monkeypatch.setattr(check, "wait_for_the_end", interrupted)
    assert phone.start() == (failure == "ctrl-c") and clean(phone)


def test_an_app_that_did_not_open_is_reported_with_the_answer_of_the_phone(phone, capsys):
    phone.opens = False
    assert not phone.start()
    said = capsys.readouterr().out
    assert "the app did not open" in said and "Error: no activity" in said and "com.example.other" in said and "To stop" not in said


def test_ctrl_c_does_not_stop_the_program_that_cleans_the_phone():
    answers = iter([KeyboardInterrupt, KeyboardInterrupt, 0])

    def wait():
        if (answer := next(answers)) is KeyboardInterrupt:
            raise KeyboardInterrupt
        return answer
    assert load(INTEGRATION / "run_dms_integration.py").wait_through_ctrl_c(SimpleNamespace(wait=wait)) == 0


# ======================================================================================= sign-in, label and release
def test_the_printed_sign_in_is_the_one_the_app_accepts():
    said = load(INTEGRATION / "run_dms_integration.py").sign_in_text()
    data = load(INTEGRATION / "scenario_data.py")
    assert f"password != '{data.TEST_PASSWORD}'" in (INTEGRATION / "gmp_test_session.dart").read_text(encoding="utf-8")
    assert data.TEST_PASSWORD in said and all(f"{uid}@example.test" in said for uid in data.MANUAL_PATIENTS)
    assert [a for a, _ in data.MANUAL_PATIENTS.values()] == [(), ("milk",), ()]
    assert not set(data.MANUAL_PATIENTS) & {*data.UI_PATIENTS, *data.pool_uids()}


def test_the_app_by_hand_always_shows_the_label():
    source = (INTEGRATION / "gmp_manual_app.dart").read_text(encoding="utf-8")
    assert "'TEST - synthetic data, not medical advice'" in source and "runApp(TestLabel(child: testApp()))" in source


def test_only_the_manual_release_treats_the_added_foods_as_approved(tmp_path):
    pytest.importorskip("dms_ml", reason="needs the ML library")
    release_files = load(INTEGRATION / "synthetic_release.py").release_files
    plain, manual = tmp_path / "plain", tmp_path / "manual"
    plain.mkdir(), manual.mkdir()
    by_hand = release_files(manual, treat_all_foods_as_approved=True)
    usual = release_files(plain)                              # afterwards: the manual one left nothing behind
    size = lambda r: (len(r["CATALOGUE"][1].foods), len(r["TEMPLATE_REGISTRY"][1].templates))           # noqa: E731
    assert size(usual) == (39, 21) and size(by_hand) == (53, 33)         # without the withdrawn fava beans
    local = {t.template_id for t in by_hand["TEMPLATE_REGISTRY"][1].templates} - {t.template_id for t in usual["TEMPLATE_REGISTRY"][1].templates}
    assert len(local) == 12 and "MT-RCP-0107" in local and "MT-RCP-0105" not in local
    assert not any("usda_fdc:173753" in r["CATALOGUE"][1].foods for r in (usual, by_hand))
    assert all(r["CATALOGUE"][1].catalogue_id == "gmp-released-synthetic-release" for r in (usual, by_hand))
    from dms_ml.meal_plan import catalogue, policy, templates
    assert not (catalogue.PRODUCTION_CATALOGUES or templates.PRODUCTION_TEMPLATE_REGISTRIES or policy.PRODUCTION_POLICIES)
