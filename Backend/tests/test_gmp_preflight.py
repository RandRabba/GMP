"""GMP start-up configuration check (app/gmp/meal_plans/preflight.py) and the CORS Retry-After exposure."""
from __future__ import annotations

import hashlib
import json

import pytest

from app.gmp.meal_plans import preflight

SECRET = "s" * 40


def _prod(tmp_path, **over):
    creds = tmp_path / "sa.json"
    creds.write_text(json.dumps({"type": "service_account", "project_id": "staging-project",
                                 "client_email": "test@example.test", "private_key": "synthetic"}), encoding="utf-8")
    env = {"DMS_FIREBASE_PROJECT_ID": "staging-project", "DMS_FIREBASE_CREDENTIALS": str(creds),
           "DMS_SYSTEM_BACKEND_URL": "https://system.example.test", "DMS_GMP_SERVICE_SECRET": SECRET,
           "DMS_CORS_ORIGINS": "https://dashboard.example.test", "DMS_CORS_ORIGIN_REGEX": "",
           "DMS_JWT_SECRET": "j" * 40}
    env.update(over)
    return {k: v for k, v in env.items() if v is not None}


def test_a_complete_production_configuration_passes_but_reports_missing_activation(tmp_path):
    rep = preflight.check(_prod(tmp_path))
    assert rep["ok"] and rep["errors"] == []
    assert set(rep["activation"].values()) == {"not pinned"}
    assert any("every generation request will be refused" in w for w in rep["warnings"])


def test_a_key_of_another_project_than_the_sign_in_project_is_reported_without_naming_either(tmp_path):
    rep = preflight.check(_prod(tmp_path, DMS_FIREBASE_PROJECT_ID="other-project"))
    assert rep["ok"] and [w for w in rep["warnings"] if "another project" in w]              # possible, so no error
    assert "staging-project" not in json.dumps(rep) and "other-project" not in json.dumps(rep)
    assert not [w for w in preflight.check(_prod(tmp_path))["warnings"] if "another project" in w]


LIVE, APPROVAL = "dmsa-d5604", "DMS_GMP_PRODUCTION_PROJECT_APPROVED"
SIGN_IN, KEY = "DMS_FIREBASE_PROJECT_ID", "the key file of DMS_FIREBASE_CREDENTIALS"


def _projects(tmp_path, sign_in, key, **over):
    """A complete configuration with these two projects; the key file holds a made-up private key."""
    env = _prod(tmp_path, DMS_FIREBASE_PROJECT_ID=sign_in, **over)
    path = tmp_path / "sa.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "project_id": key,
                                "private_key": "MADE-UP-PRIVATE-KEY"}), encoding="utf-8")
    return env


def _refused(report):
    return [e for e in report["errors"] if "production project" in e]


@pytest.mark.parametrize("production", [True, False], ids=["production", "development"])
@pytest.mark.parametrize("sign_in, key, named", [
    (LIVE, "staging-project", [SIGN_IN]), ("staging-project", LIVE, [KEY]), (LIVE, LIVE, [SIGN_IN, KEY]),
    (" DMSA-D5604 ", "staging-project", [SIGN_IN]), ("staging-project", "Dmsa-D5604", [KEY]),
    ("staging-project", "staging-project", []), ("dmsa-d5604-test", "dmsa-d5604-test", [])])
def test_the_live_project_is_refused_wherever_it_is_named(tmp_path, production, sign_in, key, named):
    report = preflight.check(_projects(tmp_path, sign_in, key), production=production)
    assert report["ok"] is (not named) and len(report["errors"]) == bool(named)
    for error in _refused(report):
        assert [n for n in (SIGN_IN, KEY) if n in error] == named and APPROVAL in error
    assert "MADE-UP-PRIVATE-KEY" not in json.dumps(report) and "test@example.test" not in json.dumps(report)


def test_the_live_project_is_refused_when_only_the_sign_in_project_is_set():
    assert _refused(preflight.check({"DMS_FIREBASE_PROJECT_ID": LIVE}, production=False))


@pytest.mark.parametrize("sign_in, key", [(LIVE, "staging-project"), ("staging-project", LIVE), (LIVE, LIVE)])
@pytest.mark.parametrize("approval, accepted", [
    (LIVE, True), (None, False), ("", False), (" ", False), ("1", False), ("true", False), ("yes", False),
    ("staging-project", False), ("DMSA-D5604", False), (" dmsa-d5604", False), ("dmsa-d5604,other", False)])
def test_only_the_exact_approval_allows_the_live_project(tmp_path, sign_in, key, approval, accepted):
    report = preflight.check(_projects(tmp_path, sign_in, key, **{APPROVAL: approval}))
    assert report["ok"] is accepted and bool(_refused(report)) is not accepted


def test_a_wrong_approval_value_is_not_repeated(tmp_path):
    report = preflight.check(_projects(tmp_path, LIVE, LIVE, **{APPROVAL: "pasted-here-by-mistake"}))
    assert _refused(report) and "pasted-here-by-mistake" not in json.dumps(report)


def test_the_approval_changes_no_other_rule(tmp_path):
    report = preflight.check(_projects(tmp_path, LIVE, LIVE, **{APPROVAL: LIVE, "DMS_GMP_SERVICE_SECRET": "short"}))
    assert not report["ok"] and not _refused(report) and "DMS_GMP_SERVICE_SECRET" in report["errors"][0]


@pytest.mark.parametrize("over, fragment", [
    ({"DMS_GMP_DEMO_MODE": "1"}, "DEMO_MODE"),
    ({"DMS_FIREBASE_PROJECT_ID": None}, "DMS_FIREBASE_PROJECT_ID"),
    ({"DMS_FIREBASE_CREDENTIALS": None}, "SQLite"),
    ({"DMS_FIREBASE_CREDENTIALS": "C:/nope/missing.json"}, "does not exist"),
    ({"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8085"}, "FIRESTORE_EMULATOR_HOST"),
    ({"DMS_SYSTEM_BACKEND_URL": None}, "DMS_SYSTEM_BACKEND_URL"),
    ({"DMS_SYSTEM_BACKEND_URL": "http://system.example.test"}, "https"),
    ({"DMS_SYSTEM_BACKEND_URL": "https://localhost:8000"}, "non-local"),
    ({"DMS_GMP_SERVICE_SECRET": "short"}, "32 characters"),
    ({"DMS_GMP_SERVICE_SECRET": "j" * 40}, "must differ"),
    ({"DMS_GMP_RATE_LIMITS": "off"}, "rate limiting must stay on"),
    ({"DMS_GMP_RATE_LIMITS": "generate=x/60"}, "bad entry"),
    ({"DMS_GMP_FIRESTORE_TIMEOUT_SECONDS": "0"}, "(0, 120]"),
    ({"DMS_GMP_FIRESTORE_TIMEOUT_SECONDS": "soon"}, "number of seconds"),
    ({"DMS_CORS_ORIGINS": "*"}, "never '*'"),
    ({"DMS_CORS_ORIGINS": "http://dashboard.example.test"}, "https in production"),
    ({"DMS_CORS_ORIGINS": "https://dashboard.example.test/app"}, "not an origin"),
    ({"DMS_CORS_ORIGIN_REGEX": ".*"}, "every origin"),
    ({"DMS_CORS_ORIGIN_REGEX": "("}, "regular expression"),
])
def test_each_production_misconfiguration_is_an_error(tmp_path, over, fragment):
    rep = preflight.check(_prod(tmp_path, **over))
    assert not rep["ok"] and any(fragment in e for e in rep["errors"]), rep["errors"]


@pytest.mark.parametrize("content", ["", "not json", "[]", "{}", '{"type": "authorized_user", "project_id": "p", '
                                     '"client_email": "e", "private_key": "synthetic-value"}',
                                     '{"type": "service_account", "project_id": "p", "client_email": "e"}'])
@pytest.mark.parametrize("production", [True, False])
def test_a_file_that_is_no_service_account_key_is_an_error_and_its_content_is_never_shown(tmp_path, content, production):
    f = tmp_path / "wrong.json"
    f.write_text(content, encoding="utf-8")
    rep = preflight.check(_prod(tmp_path, DMS_FIREBASE_CREDENTIALS=str(f)), production=production)
    assert any("not a service-account key file" in e for e in rep["errors"])
    assert "synthetic-value" not in json.dumps(rep)


def test_pinned_inputs_must_come_in_pairs_and_match_their_content(tmp_path):
    """The accept path and every other rejection run on a real built release in test_gmp_release_integrity.py."""
    f = tmp_path / "policy.json"
    f.write_text('{"synthetic": true}', encoding="utf-8")
    file_hash = hashlib.sha256(f.read_bytes()).hexdigest()              # a file hash is not the content hash
    for over, frag in (({"DMS_GMP_POLICY_PATH": str(f)}, "set together"),
                       ({"DMS_GMP_POLICY_PATH": str(f), "DMS_GMP_POLICY_SHA256": "abc"}, "not a SHA-256"),
                       ({"DMS_GMP_POLICY_PATH": str(f), "DMS_GMP_POLICY_SHA256": "0" * 64}, "does not match"),
                       ({"DMS_GMP_POLICY_PATH": str(f), "DMS_GMP_POLICY_SHA256": file_hash}, "does not match"),
                       ({"DMS_GMP_POLICY_PATH": str(tmp_path / "x"), "DMS_GMP_POLICY_SHA256": file_hash},
                        "does not exist")):
        rep = preflight.check(_prod(tmp_path, **over))
        assert not rep["ok"] and rep["activation"]["policy"] == "invalid"
        assert any(frag in e for e in rep["errors"])


def test_development_mode_accepts_a_local_setup_and_never_prints_secret_values(tmp_path, monkeypatch, capsys):
    rep = preflight.check({"DMS_GMP_RATE_LIMITS": "off"}, production=False)
    assert rep["ok"] and rep["mode"] == "development"
    for k in list(__import__("os").environ):
        if k.startswith("DMS_"):
            monkeypatch.delenv(k)
    monkeypatch.setenv("DMS_GMP_SERVICE_SECRET", "x" * 10 + "TOPSECRET")
    assert preflight.main([]) == 1
    out = capsys.readouterr().out
    assert "TOPSECRET" not in out and json.loads(out)["ok"] is False


def test_browsers_can_read_retry_after_on_a_cors_response():
    from fastapi.testclient import TestClient

    from app.main import app
    r = TestClient(app).get("/gmp/health", headers={"Origin": "http://localhost:5173"})
    assert "retry-after" in r.headers.get("access-control-expose-headers", "").lower()


def test_a_missing_ml_library_and_a_leftover_sqlite_path_are_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(preflight, "_ml_available", lambda: False)
    rep = preflight.check(_prod(tmp_path, DMS_SQLITE_PATH="C:/tmp/dms.db"))
    assert not rep["ok"] and any("dms_ml.meal_plan" in e for e in rep["errors"])
    assert any("DMS_SQLITE_PATH" in w for w in rep["warnings"])
    monkeypatch.setattr(preflight, "_ml_available", lambda: True)
    assert preflight.check(_prod(tmp_path))["ok"]
