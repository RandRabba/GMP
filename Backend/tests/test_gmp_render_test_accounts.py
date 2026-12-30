"""integration/render_test_accounts.py and the deployment files of the hosted test. No real project is contacted: Firebase
Authentication and Firestore are small stand-ins here."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND / "integration"))

import render_test_accounts as acc  # noqa: E402

P, PASSWORD = "gmp-render-test-1", "synthetic-password-1"
SECRET = "SECRET-KEY-TEXT"
PROTECTED = ["dmsa-d5604", "DMSA-D5604", " dmsa-d5604 ", "gmp-verification-test", "GMP-Verification-Test"]


class Accounts:
    def __init__(self, *emails):
        self.users = {f"uid-{n}": SimpleNamespace(uid=f"uid-{n}", email=e) for n, e in enumerate(emails)}
        self.passwords, self.fail_after = {}, None

    def list_users(self, max_results):
        return SimpleNamespace(users=list(self.users.values())[:max_results])

    def create_user(self, *, email, password, display_name):
        if self.fail_after is not None and len(self.users) >= self.fail_after:
            raise RuntimeError(f"could not create {email} with {password}")
        user = SimpleNamespace(uid=f"new-{len(self.users)}", email=email)
        self.users[user.uid], self.passwords[email] = user, password
        return user

    def update_user(self, uid, *, password):
        self.passwords[self.users[uid].email] = password

    def delete_user(self, uid):
        del self.users[uid]


class Node:
    """A collection or document of a Firestore stand-in: a dict of paths."""

    def __init__(self, store, path=""):
        self.store, self.path, self.id, self.reference = store, path, path.rpartition("/")[2], self

    def collection(self, name):
        return Node(self.store, f"{self.path}/{name}".lstrip("/"))
    document = collection

    def set(self, data):
        self.store[self.path] = data

    def delete(self):
        self.store.pop(self.path, None)

    def stream(self):
        return [Node(self.store, p) for p in self.store if p.rpartition("/")[0] == self.path]

    def collections(self, timeout):
        return [Node(self.store, name) for name in {p.split("/")[0] for p in self.store}]


@pytest.fixture
def key(tmp_path):
    def write(project=P):
        path = tmp_path / "key.json"
        path.write_text(json.dumps({"type": "service_account", "project_id": project, "private_key": SECRET,
                                    "client_email": f"a@{project}.iam.gserviceaccount.com"}), encoding="utf-8")
        return {"DMS_FIREBASE_CREDENTIALS": str(path)}
    return write


def never(*_):
    raise AssertionError("something was contacted or asked")


def go(command, key, accounts, store, ask=lambda _: PASSWORD):
    return acc.run(command, P, P, key(), connect=lambda *_: (accounts, Node(store)), ask=ask)


@pytest.mark.parametrize("command", ["check", "create", "delete"])
@pytest.mark.parametrize("project", PROTECTED)
def test_protected_projects_are_refused_before_any_contact_even_with_their_own_key(key, command, project):
    for named, again in ((project, project), (project, P), (P, project)):
        status, text = acc.run(command, named, again, key(project.strip().lower()), connect=never, readers=never, ask=never)
        assert status == 1 and "protected" in text


def test_a_wrong_target_is_refused_before_any_contact(key):
    def refused(project, again, env):
        return acc.run("create", project, again, env, connect=never, readers=never, ask=never)[0]
    assert refused(P, "gmp-render-test-2", key()) == 1                          # not the same id twice
    assert refused(P, P, key("another-project-1")) == 1
    assert refused(P, P, {**key(), "FIRESTORE_EMULATOR_HOST": "127.0.0.1:1"}) == 1
    assert refused("demo-gmp", "demo-gmp", {**key("demo-gmp"), "FIRESTORE_EMULATOR_HOST": "127.0.0.1:1"}) == 1
    assert refused(P, P, {}) == 2


def test_check_uses_the_read_only_check_of_the_project(key):
    def readers(accounts, collections):
        return lambda *_: ((lambda: accounts), (lambda: collections))
    assert acc.run("check", P, P, key(), connect=never, readers=readers(False, []))[0] == 0
    assert acc.run("check", P, P, key(), connect=never, readers=readers(True, []))[0] == 1
    assert acc.run("check", P, P, key(), connect=never, readers=readers(False, ["users"]))[0] == 1


def test_three_accounts_are_made_and_the_doctor_follows_the_first_patient_only(key):
    accounts, store = Accounts(), {}
    status, text = go("create", key, accounts, store)
    uid = {u.email: u.uid for u in accounts.users.values()}
    assert status == 0 and set(uid) == {acc.PATIENT, acc.OTHER_PATIENT, acc.DOCTOR}
    assert {store[f"users/{uid[e]}"]["role"] for e in (acc.PATIENT, acc.OTHER_PATIENT)} == {"patient"}
    assert store[f"users/{uid[acc.DOCTOR]}"]["role"] == "doctor"
    links = [p for p in store if p.startswith("doctors/") and p.count("/") == 3]
    assert links == [f"doctors/{uid[acc.DOCTOR]}/patients/{uid[acc.PATIENT]}"]
    assert store[links[0]]["patientUid"] == uid[acc.PATIENT] and len(store) == 5
    assert not any(x in text for x in (PASSWORD, SECRET, *uid.values()))


def test_an_interrupted_run_is_completed_and_shows_only_the_kind_of_error(key):
    accounts, store = Accounts(), {}
    accounts.fail_after = 2
    status, text = go("create", key, accounts, store)
    assert status == 2 and "RuntimeError" in text and PASSWORD not in text and "example.com" not in text
    accounts.fail_after = None
    assert go("create", key, accounts, store, lambda _: "another-password-2")[0] == 0
    assert len(accounts.users) == 3 and set(accounts.passwords.values()) == {"another-password-2"} and len(store) == 5


def test_a_project_with_another_account_is_left_alone(key):
    accounts, store = Accounts("person@example.org"), {}
    status, text = go("create", key, accounts, store, never)
    assert status == 1 and "other sign-in accounts" in text and len(accounts.users) == 1 and not store
    assert "person" not in text


@pytest.mark.parametrize("typed, why", [(["short"], "fewer than"), ([PASSWORD, PASSWORD + "x"], "different")])
def test_a_bad_password_creates_nothing_and_is_not_shown(key, typed, why):
    accounts, store, answers = Accounts(), {}, iter(typed)
    status, text = go("create", key, accounts, store, lambda _: next(answers))
    assert status == 1 and why in text and not accounts.users and not store and not any(t in text for t in typed)


def test_passwords_come_only_from_the_keyboard(key, monkeypatch):
    monkeypatch.setattr(acc.getpass, "getpass", never)
    monkeypatch.setattr(sys, "stdin", io.StringIO(f"{PASSWORD}\n" * 6))         # a file or a pipe
    accounts = Accounts()
    status, text = go("create", key, accounts, {}, acc.hidden)
    assert status == 1 and "keyboard" in text and not accounts.users
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(acc.getpass, "getpass", lambda prompt: PASSWORD)
    assert go("create", key, accounts, {}, acc.hidden)[0] == 0
    with pytest.raises(SystemExit):                                              # there is no option for a password
        acc.main(["create", "--project", P, "--confirm-dedicated", P, "--password", PASSWORD])


def test_delete_removes_exactly_the_three_accounts_and_can_be_repeated(key):
    accounts, store = Accounts(), {}
    assert go("create", key, accounts, store)[0] == 0
    accounts.users["x"] = SimpleNamespace(uid="x", email="person@example.org")
    store.update({"users/x": {}, "gmpServiceAssertions/a": {}})
    status, text = go("delete", key, accounts, store, never)
    assert status == 0 and list(accounts.users) == ["x"] and set(store) == {"users/x", "gmpServiceAssertions/a"}
    assert "3 synthetic" in text and "gmpServiceAssertions" in text
    status, text = go("delete", key, accounts, store, never)
    assert status == 0 and "DELETED: 0" in text and list(accounts.users) == ["x"]


# ------------------------------------------------------------------------------------- the deployment of rules and indexes
def _json(name):
    return json.loads((BACKEND / name).read_text(encoding="utf-8"))


def test_the_hosted_test_gets_gmps_indexes_and_rules_and_the_index_of_the_doctor_link():
    config, gmp = _json("firebase.render-test.json")["firestore"], _json("firebase.gmp-test.json")["firestore"]
    assert config["rules"] == gmp["rules"]                                                             # deny all
    indexes = _json(config["indexes"])
    assert indexes["indexes"] == _json(gmp["indexes"])["indexes"]
    (override,) = indexes["fieldOverrides"]
    assert (override["collectionGroup"], override["fieldPath"]) == ("patients", "patientUid")
    assert {"order": "ASCENDING", "queryScope": "COLLECTION_GROUP"} in override["indexes"]
    assert len(override["indexes"]) == 4                                        # and the three automatic ones stay


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
@pytest.mark.parametrize("project, allowed", [("dmsa-d5604", False), ("gmp-verification-test", False),
                                              ("GMP-VERIFICATION-TEST", False), ("", False), (P, True)])
def test_the_deployment_to_a_protected_project_is_stopped(project, allowed):
    command = _json("firebase.render-test.json")["firestore"]["predeploy"].split()
    p = subprocess.run(command, cwd=BACKEND, env={**os.environ, "GCLOUD_PROJECT": project}, capture_output=True, text=True)
    assert (p.returncode == 0) is allowed and ("REFUSED" in p.stderr) is not allowed


def test_the_guide_names_only_things_that_exist():
    guide = (BACKEND.parent / "Audits_And_Reports" / "GMP_RENDER_TEST_GUIDE.md").read_text(encoding="utf-8")
    for name in re.findall(r"(?:integration/|firebase\.)[\w.-]+\.(?:py|json)", guide):
        assert (BACKEND / name).is_file(), name
    assert all(email in guide for email in acc.ACCOUNTS)
    # every deploy command names GMP's own configuration and a project
    deploys = [line for line in guide.splitlines() if re.match(r"\s*firebase deploy ", line)]
    assert deploys and all("--config firebase.render-test.json" in d and "--project" in d for d in deploys)
