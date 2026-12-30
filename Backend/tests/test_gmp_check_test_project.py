"""integration/check_test_project.py: only an exactly named, empty, unused test project is confirmed, and nothing is
ever written. No real project is contacted here. The last test needs a local emulator."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "integration"))

import check_test_project as chk  # noqa: E402

P = "gmp-firestore-test"
SECRET = "SECRET-KEY-TEXT"


@pytest.fixture
def key(tmp_path):
    def write(project=P, **over):
        path = tmp_path / "key.json"
        path.write_text(json.dumps({"type": "service_account", "project_id": project, "private_key": SECRET,
                                    "client_email": f"admin@{project}.iam.gserviceaccount.com", **over}), encoding="utf-8")
        return {"DMS_FIREBASE_CREDENTIALS": str(path)}
    return write


def project_with(collections=(), accounts=False):
    calls = []

    def connect(project, key_file, rehearsal):
        def answer(name, value):
            calls.append(name)
            if isinstance(value, Exception):
                raise value
            return value
        return (lambda: answer("accounts", accounts)), (lambda: answer("collections", collections))
    connect.calls = calls
    return connect


def never(*_):
    raise AssertionError("the project was contacted")


def test_an_empty_unused_project_is_confirmed(key):
    status, text = chk.run(P, P, key(), project_with())
    assert status == chk.OK and P in text and SECRET not in text


@pytest.mark.parametrize("project", ["dmsa-d5604", "DMSA-D5604", " dmsa-d5604 ", "Dmsa-D5604"])
def test_production_is_refused_before_any_contact_even_with_its_own_key(key, project):
    for named, confirmed in ((project, project), (project, P), (P, project)):
        status, text = chk.run(named, confirmed, key("dmsa-d5604"), never)
        assert status == chk.REFUSED and "production project" in text


@pytest.mark.parametrize("project, confirmed, env", [
    ("", "", {}), ("<project id>", "<project id>", {}), ("Gmp-Test-1", "Gmp-Test-1", {}), (P + " ", P + " ", {}),
    (P, "gmp-firestore-tes", {}), (P, P, {"GMP_FIRESTORE_REAL_PROJECT": "another-project"}),
    (P, P, {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8085"}), (P, P, {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}),
    ("demo-gmp", "demo-gmp", {}), ("demo-gmp", "demo-gmp", {"FIRESTORE_EMULATOR_HOST": "firestore.example.com:443"})])
def test_an_unclear_target_is_refused_before_any_contact(key, project, confirmed, env):
    assert chk.run(project, confirmed, {**key(), **env}, never)[0] == chk.REFUSED


def test_a_missing_or_wrong_key_stops_before_any_contact(key, tmp_path):
    assert chk.run(P, P, {}, never)[0] == chk.NOT_CONFIRMED
    assert chk.run(P, P, {"DMS_FIREBASE_CREDENTIALS": str(tmp_path / "none.json")}, never)[0] == chk.NOT_CONFIRMED
    assert chk.run(P, P, key(type="authorized_user"), never)[0] == chk.NOT_CONFIRMED
    assert chk.run(P, P, key("other-project"), never)[0] == chk.REFUSED
    assert chk.run(P, P, key(client_email="a@other-project.iam.gserviceaccount.com"), never)[0] == chk.REFUSED


def test_a_key_inside_a_repository_is_refused(key, tmp_path):
    env = key()
    (tmp_path / ".git").mkdir()
    status, text = chk.run(P, P, env, never)
    assert status == chk.REFUSED and "repository" in text


@pytest.mark.parametrize("content, status", [
    (dict(collections=["users"]), chk.REFUSED), (dict(collections=["gmp_mealplan_states"]), chk.REFUSED),
    (dict(accounts=True), chk.REFUSED), (dict(collections=PermissionError(SECRET)), chk.NOT_CONFIRMED),
    (dict(accounts=PermissionError(SECRET)), chk.NOT_CONFIRMED)])
def test_a_used_or_unreadable_project_is_never_confirmed(key, content, status):
    got, text = chk.run(P, P, key(), project_with(**content))
    assert got == status and "Do not deploy" in text and SECRET not in text and "users" not in text


def test_authentication_that_was_never_set_up_has_no_accounts(key):
    connect = project_with(accounts=ValueError("CONFIGURATION_NOT_FOUND"))
    assert chk.run(P, P, key(), connect)[0] == chk.OK and connect.calls == ["accounts", "collections"]


def test_an_unusable_key_is_not_confirmed_and_not_shown(key):
    """The real libraries refuse this invented key while reading it, without the network."""
    status, text = chk.run(P, P, key(token_uri="https://127.0.0.1:1/none"))
    assert status == chk.NOT_CONFIRMED and SECRET not in text


def test_the_protected_projects_are_the_same_everywhere():
    import test_gmp_firestore_real_project as real
    hook = (BACKEND / "integration/refuse_production_project.js").read_text(encoding="utf-8")
    assert chk.PRODUCTION_PROJECTS == real.PRODUCTION_PROJECTS and all(f'"{p}"' in hook for p in chk.PRODUCTION_PROJECTS)


@pytest.mark.skipif(not os.environ.get("FIRESTORE_EMULATOR_HOST"), reason="needs FIRESTORE_EMULATOR_HOST")
def test_on_the_emulator_nested_documents_are_found_and_only_collection_names_are_read():
    from google.auth.credentials import AnonymousCredentials
    from google.cloud import firestore
    project = f"demo-gmp-check-{os.getpid()}"
    env = {"FIRESTORE_EMULATOR_HOST": os.environ["FIRESTORE_EMULATOR_HOST"]}
    assert chk.run(project, project, env)[0] == chk.REHEARSAL
    db = firestore.Client(project=project, credentials=AnonymousCredentials())
    nested = db.document("a/missing/b/doc")                                      # "a" holds no document of its own
    nested.set({"x": 1})
    try:
        assert chk.run(project, project, env)[0] == chk.REFUSED
        assert nested.get().to_dict() == {"x": 1} and [c.id for c in db.collections()] == ["a"]
    finally:
        nested.delete()
