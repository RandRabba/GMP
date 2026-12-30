"""GMP's storage on a REAL, non-production Firestore project (opt-in). SYNTHETIC data only.

The local emulator does not enforce composite indexes or access rules and has no network delay. These tests check what
it cannot show, with the app's own FirestoreStore and service account:

    DMS_FIREBASE_CREDENTIALS=<service-account file>  GMP_FIRESTORE_REAL_PROJECT=<project id>  PYTHONPATH=../ML
    python -m pytest -rs -s tests/test_gmp_firestore_real_project.py

Deploy firestore.indexes.gmp.json to that project first. About 1,500 documents are written and deleted again.

Safety - checked before the first write:
* the project id must be given separately and equal the one in the service-account file;
* the production project of DMS is always refused;
* a project with any collection that is not GMP's is refused: it is used by something else (users, patients, readings);
* a project whose GMP collections contain anything these tests did not write is refused, so real data is never touched;
* only GMP's own collections are cleared, and only of this file's two synthetic patients.

REHEARSAL: with FIRESTORE_EMULATOR_HOST (this computer) and a "demo-" project id the same tests run on the emulator.
That checks these tests, not Firestore: it is never evidence for a real project, and the access test is skipped."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

import pytest

PROJECT = os.environ.get("GMP_FIRESTORE_REAL_PROJECT", "").strip()
KEY_FILE = os.environ.get("DMS_FIREBASE_CREDENTIALS", "").strip()
EMULATOR = os.environ.get("FIRESTORE_EMULATOR_HOST", "")
real = pytest.mark.skipif(not PROJECT, reason="set GMP_FIRESTORE_REAL_PROJECT to a non-production Firestore project")

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")
pytest.importorskip("google.cloud.firestore", reason="google-cloud-firestore is not installed")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import backup, orchestrator, plan_store  # noqa: E402
from app.main import app  # noqa: E402
from app.store import FirestoreStore, SqliteStore, StoreReadFailed, get_store  # noqa: E402
from test_gmp_meal_plans import A, B, H, body, event, make_plan, state, tick  # noqa: E402
from test_gmp_meal_replacement import confirm, env, suitable  # noqa: E402,F401

MARKER = ("gmp_storage_check", "marker")        # present only while (or after an interrupted) run of this file
PRODUCTION_PROJECTS = {"dmsa-d5604"}             # Documentation/GMP_REMAINING_BLOCKERS.md: never used for tests
APP_WAITS_SECONDS = 60                          # the patient app gives up after this time (gmp_meal_plan.dart)


def target_problem(project: str, key_file: str, emulator: str) -> str | None:
    """Why these tests must not run against this target; None when they may."""
    if project.lower() in PRODUCTION_PROJECTS:
        return "this is the production project"
    if emulator:
        local = emulator.split(":")[0] in ("127.0.0.1", "localhost")
        return None if local and project.startswith("demo-") else \
            "FIRESTORE_EMULATOR_HOST is set: only a local emulator and a demo- project are possible"
    if project.startswith("demo-"):
        return "a demo- project exists only on the emulator: set FIRESTORE_EMULATOR_HOST"
    try:
        with open(key_file, encoding="utf-8") as f:
            owner = json.load(f).get("project_id")
    except (OSError, ValueError, AttributeError):
        return "DMS_FIREBASE_CREDENTIALS is not a readable service-account file"
    return None if owner == project else "the service-account file belongs to another project"


def other_collections(names) -> list[str]:
    """Top-level collections that do not belong to GMP's meal plans or to this file."""
    return sorted(set(names) - {*backup.COLLECTIONS, MARKER[0]})


def foreign_documents(store) -> list[str]:
    """Collections with documents these tests did not write. Service assertions carry no patient, so without the marker
    of an earlier, interrupted run any document at all counts as foreign."""
    ours = store.get(*MARKER) is not None
    return [c for c in backup.COLLECTIONS
            if any(not ours or (c != plan_store.ASSERTIONS and d.get("patient_id") not in (A, B))
                   for d in store.query(c))]


def clear(store) -> None:
    found = foreign_documents(store)
    if found:
        pytest.fail(f"REFUSED: {', '.join(found)} contain documents these tests did not write. Nothing was changed.",
                    pytrace=False)
    for coll in backup.COLLECTIONS:
        for d in store.query(coll):
            store.delete(coll, d["id"])


def _store() -> FirestoreStore:
    if EMULATOR:
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import firestore
        s = FirestoreStore.__new__(FirestoreStore)
        s._db = firestore.Client(project=PROJECT, credentials=AnonymousCredentials())
        return s
    return FirestoreStore(KEY_FILE)                          # exactly what the service itself does


@pytest.fixture(scope="module")
def shared():
    problem = target_problem(PROJECT, KEY_FILE, EMULATOR)
    if problem:
        pytest.fail(f"REFUSED: {problem}. Nothing was changed.", pytrace=False)
    print("\nREHEARSAL on the emulator: not evidence for a real project" if EMULATOR else f"\nREAL project {PROJECT}")
    s = plan_store.for_gmp(_store())
    used = other_collections(c.id for c in s._db.collections(timeout=30))
    if used:
        pytest.fail(f"REFUSED: something else uses this project ({len(used)} other collections). Nothing was changed.",
                    pytrace=False)
    clear(s)                                                 # refuses foreign data before the first write
    s.set(*MARKER, {"purpose": "GMP storage tests with synthetic data"})
    yield s
    clear(s)
    s.delete(*MARKER)


@pytest.fixture
def store(request, tmp_path):
    if request.node.get_closest_marker("skipif") is None:    # the checks of this file's own guards need no Firestore
        yield SqliteStore(str(tmp_path / "t.db"))
        return
    s = request.getfixturevalue("shared")
    clear(s)
    app.dependency_overrides[get_store] = lambda: s
    yield s
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------------------------- the real project
@real
def test_every_query_of_gmp_runs_so_every_index_exists(env):  # noqa: F811
    plan, s, failed = make_plan(env), env["store"], []
    suitable(env, plan)
    for name, query in {"current state": lambda: plan_store.load_state(s, A),
                        "state history": lambda: plan_store.state_history(s, A),
                        "days of a plan": lambda: plan_store.load_plan(s, plan["plan_id"], A),
                        "latest snapshot": lambda: plan_store.latest_snapshot(s, A),
                        "expired assessments": lambda: plan_store.purge_expired_assessments(s, tick(env, 60))}.items():
        try:
            assert query()
        except StoreReadFailed as e:
            failed.append(f"{name}: {type(e.__cause__).__name__}")
    assert not failed, f"deploy firestore.indexes.gmp.json and wait until every index is ready: {failed}"


@real
@pytest.mark.parametrize("days", [7, 90])
def test_a_plan_is_stored_and_read_back_within_the_apps_waiting_time(env, days):  # noqa: F811
    t = time.monotonic()
    plan = make_plan(env, duration=days)
    created = time.monotonic() - t
    got = env["client"].get("/gmp/meal-plans/active", headers=H(A))
    read = time.monotonic() - t - created
    print(f"\n{days} days: created in {created:.1f} s, read in {read:.1f} s")
    assert got.json()["plan"] == plan and len(plan["days"]) == days
    assert max(created, read) < APP_WAITS_SECONDS / 2        # half of it is kept for the System Backend and the network


@real
def test_a_repeated_request_a_replacement_and_the_other_patient(env):  # noqa: F811
    plan = make_plan(env)
    again = env["client"].post("/gmp/meal-plans", json=body(), headers=H(A))
    assert again.status_code in (200, 201) and again.json()["plan"] == plan
    r = confirm(env, plan["plan_id"], suitable(env, plan)[1]["chosen"]["assessment_id"])
    assert r.status_code == 201, r.text
    st = state(env)
    assert [v.status for v in st.versions] == ["superseded", "active"]
    assert env["client"].get(f"/gmp/meal-plans/{st.active_plan_id}", headers=H(B)).status_code == 404


@real
def test_one_regeneration_then_a_hold_that_only_the_doctor_clears(env):  # noqa: F811
    make_plan(env)
    assert event(env, "ev-1", "critical").status_code == 202
    assert event(env, "ev-1", "critical").json()["action"] == "duplicate"
    assert event(env, "ev-2", "critical").json()["action"] == "hold_set"
    assert len(state(env).versions) == 2
    assert env["client"].post("/gmp/meal-plans", json=body("req-000009"), headers=H(A)).status_code == 409
    ok = env["client"].post("/gmp/meal-plans/holds/clear", json={"patient_uid": A, "decision_reference": "test"},
                            headers=H("doctor1"))
    assert ok.status_code == 200 and state(env).active_hold is None


@real
def test_simultaneous_writers_and_requests_have_one_winner(env):  # noqa: F811
    from concurrent.futures import ThreadPoolExecutor
    make_plan(env)
    base = state(env)

    def commit(_):
        try:
            return plan_store.commit_state(env["store"], base, base.model_copy(update={"revision": base.revision + 1}))
        except plan_store.StateConflict:
            return None

    def request(_):
        return orchestrator.request_plan(env["store"], identity=fx.FakeVerifier().verify(f"tok-{B}"),
                                         request_id="req-same-0001", duration_days=7, start_date=fx.START,
                                         time_zone="Asia/Bahrain", source=env["source"], engine=fx.engine(),
                                         now=fx.NOW).kind
    with ThreadPoolExecutor(6) as pool:
        assert sum(x is not None for x in pool.map(commit, range(6))) == 1
        assert "generated" in list(pool.map(request, range(4)))
    assert len(state(env, B).versions) == 1


@real
def test_a_backup_restores_everything_into_the_emptied_project(env):  # noqa: F811
    from datetime import datetime, timezone
    plan = make_plan(env)
    event(env, "ev-1", "critical")
    event(env, "ev-2", "critical")
    before, lines = state(env), backup.export_lines(env["store"], datetime.now(timezone.utc))
    clear(env["store"])
    assert state(env) is None
    assert backup.restore(env["store"], lines)["restored"] is True
    assert state(env) == before and before.active_hold is not None
    assert plan_store.load_plan(env["store"], plan["plan_id"], A)


@real
@pytest.mark.skipif(bool(EMULATOR), reason="the emulator has no access rules here: only a real project can show this")
def test_nobody_reads_gmp_data_without_the_service_account(env):  # noqa: F811
    make_plan(env)
    for coll in backup.COLLECTIONS:
        url = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents/{coll}?pageSize=1"
        with pytest.raises(urllib.error.HTTPError) as refused:
            urllib.request.urlopen(url, timeout=15)
        assert refused.value.code in (401, 403), coll


# ------------------------------------------------------------------------- the guards above (always run, no Firestore)
def test_the_wrong_target_is_refused_before_anything_is_written(tmp_path):
    key = tmp_path / "key.json"
    key.write_text(json.dumps({"project_id": "gmp-staging"}), encoding="utf-8")
    assert target_problem("gmp-staging", str(key), "") is None
    assert "another project" in target_problem("gmp-stagin", str(key), "")
    assert "not a readable" in target_problem("gmp-staging", str(tmp_path / "none.json"), "")
    assert target_problem("demo-x", str(key), "") and target_problem("gmp-staging", str(key), "127.0.0.1:8085")
    assert target_problem("demo-x", "", "firestore.example.com:443")
    assert target_problem("demo-x", "", "127.0.0.1:8085") is None


def test_the_production_project_is_refused_even_with_its_own_service_account(tmp_path):
    key = tmp_path / "key.json"
    for project in PRODUCTION_PROJECTS:
        key.write_text(json.dumps({"project_id": project}), encoding="utf-8")
        assert "production" in target_problem(project, str(key), "")
        assert "production" in target_problem(project.upper(), str(key), "")


def test_a_project_that_something_else_uses_is_recognised():
    assert other_collections([*backup.COLLECTIONS, MARKER[0]]) == []
    assert other_collections(["users", plan_store.STATES, "patients"]) == ["patients", "users"]


@pytest.mark.parametrize("doc, marker, refused", [
    ({"patient_id": "a-real-patient"}, False, True), ({"patient_id": "a-real-patient"}, True, True),
    ({"patient_id": A}, False, True), ({"patient_id": A}, True, False)])
def test_a_database_with_other_data_is_refused_and_stays_unchanged(store, doc, marker, refused):
    store.create(plan_store.STATES, "x", doc)
    store.create(plan_store.ASSERTIONS, "y", {"exp": 1})
    if marker:
        store.set(*MARKER, {})
    if refused:
        with pytest.raises(pytest.fail.Exception, match="REFUSED"):
            clear(store)
        assert store.get(plan_store.STATES, "x") and store.get(plan_store.ASSERTIONS, "y")
    else:
        clear(store)
        assert not store.query(plan_store.STATES) and not store.query(plan_store.ASSERTIONS)
