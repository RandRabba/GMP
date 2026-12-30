"""integration/staging_check.py, the check of the first hosted environment, REHEARSED on this computer: the real app over real
HTTP with GMP's real token check, and a stand-in for Firebase sign-in. It proves that the script passes for a correct
service, fails for a wrong one, and gives nothing away. It is no evidence for a hosted service or for Firebase."""
from __future__ import annotations

import contextlib
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import uvicorn  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from app.gmp.meal_plans import metrics  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from test_gmp_meal_plans import PROJECT, _token, _verifier, env  # noqa: E402,F401

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "integration"))
import staging_check  # noqa: E402

PASSWORD, API_KEY, METRICS = "synthetic-password-1", "synthetic-web-key-1", "synthetic-metrics-token-0123456789ab"
UIDS = {"patient@example.org": "patientA", "other@example.org": "patientB", "doctor@example.org": "doctor1"}


@contextlib.contextmanager
def served():
    """The real app over HTTP on this computer. -> its address"""
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="critical"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(200):
            if server.started:
                break
            time.sleep(0.05)
        yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join(timeout=20)


@contextlib.contextmanager
def sign_in_service(uids, make_token):
    """Answers like Google's sign-in address for synthetic accounts. -> its address"""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            ok = body["password"] == PASSWORD and self.headers["X-Goog-Api-Key"] == API_KEY and body["email"] in uids
            uid = uids.get(body["email"])
            data = json.dumps({"localId": uid, "idToken": make_token(uid)} if ok else {"error": {}}).encode()
            self.send_response(200 if ok else 400)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/sign-in"
    finally:
        server.shutdown()
        server.server_close()


def settings(url, project=PROJECT, emails=tuple(UIDS), **over):
    accounts = {f"GMP_STAGING_{who}_{k}": v for who, email in zip(staging_check.ACCOUNTS, emails)
                for k, v in (("EMAIL", email), ("PASSWORD", PASSWORD))}
    values = {"GMP_STAGING_URL": url, "GMP_STAGING_FIREBASE_PROJECT": project, "GMP_STAGING_FIREBASE_API_KEY": API_KEY,
              "GMP_STAGING_METRICS_TOKEN": METRICS, **accounts, **over}
    return {k: v for k, v in values.items() if v is not None}


def check(url, sign_in, tmp_path, *options, **over):
    """-> (exit status, {check: (result, detail)}, the whole report)"""
    path = tmp_path / f"report-{time.time_ns()}.json"
    code = staging_check.main(["--synthetic-accounts-only", "--sign-in-address", sign_in, "--report", str(path), *options],
                              settings(url, **over))
    report = json.loads(path.read_text(encoding="utf-8"))
    return code, {x["check"]: (x["result"], x["detail"]) for x in report["results"]}, report


def production_cors(monkeypatch):
    """A production CORS setting. The app reads it when it starts, so the middleware is made again. -> its options"""
    options = next(m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware").kwargs
    monkeypatch.setitem(options, "allow_origin_regex", None)
    monkeypatch.setitem(options, "allow_origins", ["https://app.example.org"])
    monkeypatch.setattr(app, "middleware_stack", None)
    return options


@pytest.fixture
def service(env, monkeypatch):  # noqa: F811
    """As hosted before any release: production configuration without released inputs, real token check."""
    from app.gmp.meal_plans.orchestrator import production_engine_config
    app.dependency_overrides[r.get_token_verifier] = _verifier
    app.dependency_overrides[r.get_engine_config] = production_engine_config
    monkeypatch.setenv(metrics.TOKEN_ENV, METRICS)
    today = env["clock"]["now"].date().isoformat()                               # the fixtures' clock stands still
    monkeypatch.setattr(staging_check.Run, "start_date", staticmethod(lambda: today))
    cors = production_cors(monkeypatch)
    with served() as url, sign_in_service(UIDS, lambda uid: _token(claims={"sub": uid})) as sign_in:
        yield url, sign_in, env, cors
    app.middleware_stack = None


def test_a_correct_service_without_a_release_passes_and_nothing_secret_is_shown(service, tmp_path, capsys):
    url, sign_in, *_ = service
    code, got, report = check(url, sign_in, tmp_path, "--idle-seconds", "1",
                              GMP_STAGING_WEB_ORIGIN="https://app.example.org")
    not_run = {k for k, v in got.items() if v[0] == "NOT RUN"}
    assert not_run == {"https_only", "isolation"} and all(v[0] != "FAIL" for v in got.values()), got
    assert code == 3 and report["count"] == {"PASS": 14, "FAIL": 0, "NOT RUN": 2}
    assert "nothing is released" in got["generation"][1] and "REHEARSAL" in report["kind"]
    assert report["sign_in"] == "stand-in, not Firebase"
    shown = capsys.readouterr().out + json.dumps(report)
    for secret in (PASSWORD, API_KEY, METRICS, *UIDS, *UIDS.values(), "eyJ"):
        assert secret not in shown


def test_missing_settings_are_not_run_and_never_a_pass(service, tmp_path):
    url, sign_in, *_ = service
    code, got, _ = check(url, sign_in, tmp_path, GMP_STAGING_DOCTOR_EMAIL=None, GMP_STAGING_METRICS_TOKEN=None)
    assert code == 3 and {got[k][0] for k in ("doctor_sign_in", "doctor", "metrics")} == {"NOT RUN"}
    code, got, _ = check(url, sign_in, tmp_path, GMP_STAGING_PATIENT_PASSWORD="wrong")
    assert code == 1 and got["patient_sign_in"] == ("FAIL", "Firebase refused the sign-in (400)")
    assert {got[k][0] for k in ("altered_token", "patient_data", "generation", "doctor")} == {"NOT RUN"}


def _anyone_is_the_doctor():
    class Authority:
        def linked_doctor(self, identity, patient_uid):
            return identity.uid
    return Authority()


def _unreachable():
    raise HTTPException(503, "unavailable")


def _accept_everything():
    import jwt
    from app.gmp.meal_plans.identity import InvalidIdentity, VerifiedIdentity

    class Verifier:                                                       # reads the claims, checks no signature
        def verify(self, token):
            try:
                return VerifiedIdentity(jwt.decode(token, options={"verify_signature": False})["sub"], token)
            except jwt.PyJWTError:
                raise InvalidIdentity("x") from None
    return Verifier()


@pytest.mark.parametrize("dependency, fault, noticed", [
    (r.get_doctor_authority, _anyone_is_the_doctor, {"isolation", "doctor"}),
    (r.get_token_verifier, _accept_everything, {"no_sign_in", "altered_token"}),
    (r.get_data_source, _unreachable, {"patient_data", "generation"}),
    (r.get_gmp_store, _unreachable, {"patient_sign_in", "other_sign_in", "doctor_sign_in"}),
], ids=["every account is a doctor", "signatures are not checked", "System Backend unreachable", "database unreachable"])
def test_a_wrong_service_is_noticed(service, tmp_path, dependency, fault, noticed):
    url, sign_in, *_ = service
    app.dependency_overrides[dependency] = fault
    code, got, _ = check(url, sign_in, tmp_path)
    assert code == 1 and noticed <= {k for k, v in got.items() if v[0] == "FAIL"}, got


def test_an_open_cors_setting_and_a_leaking_counter_are_noticed(service, tmp_path, monkeypatch):
    url, sign_in, _, cors = service
    monkeypatch.setitem(cors, "allow_origins", ["*"])
    app.middleware_stack = None
    monkeypatch.setattr(metrics.metrics, "render", lambda: 'gmp_requests_total{route="/gmp/patientA"} 1')
    code, got, _ = check(url, sign_in, tmp_path)
    assert code == 1 and got["cors"][0] == got["metrics"][0] == "FAIL"


@pytest.mark.parametrize("confirmed, over, why", [
    (False, {}, "--synthetic-accounts-only"),
    (True, {"GMP_STAGING_FIREBASE_PROJECT": "DMSA-d5604"}, "production project"),
    (True, {"GMP_STAGING_FIREBASE_PROJECT": None}, "required"),
    (True, {"GMP_STAGING_URL": "http://gmp.example.org"}, "https"),
    (True, {"GMP_STAGING_URL": "https://name:secret@gmp.example.org"}, "https"),
    (True, {"GMP_STAGING_URL": "https://gmp.example.org/other"}, "https")])
def test_unsafe_targets_are_refused_before_any_request(monkeypatch, capsys, confirmed, over, why):
    def never(*args, **kw):
        raise AssertionError("a request was sent")
    for name in ("Client", "get", "post"):
        monkeypatch.setattr(staging_check.httpx, name, never)
    options = ["--synthetic-accounts-only"] if confirmed else []
    assert staging_check.main(options, settings("https://gmp.example.org", **over)) == 2
    out = capsys.readouterr().out
    assert why in out and "secret" not in out
    assert staging_check.main(["--synthetic-accounts-only", "--sign-in-address", "http://127.0.0.1:9/x"],
                              settings("https://gmp.example.org")) == 2


def test_an_existing_report_is_never_overwritten(tmp_path):
    path = tmp_path / "report.json"
    path.write_text("earlier evidence")
    assert staging_check.main(["--synthetic-accounts-only", "--report", str(path)], settings("https://gmp.example.org")) == 2
    assert path.read_text() == "earlier evidence"
