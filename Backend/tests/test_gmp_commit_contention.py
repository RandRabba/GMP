"""Concurrent writers of one patient's state: Firestore refuses a losing create with AlreadyExists or with ABORTED.

Both mean "another writer was faster": the commit reloads the state and decides again. An outage or a lost response is
different: its outcome is unknown and it is never retried inside the request. The ABORTED answers are INJECTED here, so
these tests need no emulator; the real race is test_threads_racing_for_the_same_revision_exactly_one_wins."""
import threading
import time

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import orchestrator, plan_store  # noqa: E402
from app.main import app  # noqa: E402
from app.store import CreateAborted, CreateOutcomeUnknown, get_store  # noqa: E402
from test_gmp_meal_plans import A, H, env, event, make_plan, run_endpoint, state, tick  # noqa: E402,F401


def fail_state_commits(env, monkeypatch, error, times, skip=0):  # noqa: F811
    """The next ``times`` state commits (after ``skip`` good ones) raise ``error`` and store nothing; -> the counter."""
    real, seen = env["store"].create, {"n": 0, "failed": 0}

    def create(coll, doc_id, data):
        if coll == plan_store.STATES:
            seen["n"] += 1
            if skip < seen["n"] <= skip + times:
                seen["failed"] += 1
                raise error(f"{coll}/{doc_id}: injected")
        return real(coll, doc_id, data)
    monkeypatch.setattr(env["store"], "create", create)
    return seen


def test_an_aborted_commit_is_a_state_conflict_and_an_unknown_outcome_is_not(env, monkeypatch):  # noqa: F811
    make_plan(env)
    base = state(env)
    new = base.model_copy(update={"revision": base.revision + 1})
    with monkeypatch.context() as m:
        fail_state_commits(env, m, CreateAborted, 1)
        with pytest.raises(plan_store.StateConflict):
            plan_store.commit_state(env["store"], base, new)
    with monkeypatch.context() as m:
        fail_state_commits(env, m, CreateOutcomeUnknown, 1)
        with pytest.raises(CreateOutcomeUnknown):
            plan_store.commit_state(env["store"], base, new)
    assert state(env) == base                                             # neither attempt changed anything


def test_a_critical_reading_whose_commit_is_aborted_is_recorded_exactly_once(env, monkeypatch):  # noqa: F811
    make_plan(env)
    seen = fail_state_commits(env, monkeypatch, CreateAborted, 2)
    res = event(env, "ev-crit-1", "critical")
    assert res.status_code in (200, 202), res.text
    assert seen["failed"] == 2 and len(state(env).episodes) == 1
    assert event(env, "ev-crit-1", "critical").json()["action"] == "duplicate"
    assert len(state(env).episodes) == 1


def test_endless_contention_still_ends_with_a_retryable_answer(env, monkeypatch):  # noqa: F811
    make_plan(env)
    before = state(env)
    seen = fail_state_commits(env, monkeypatch, CreateAborted, 99)
    assert event(env, "ev-crit-1", "critical").status_code == 503
    assert seen["n"] == orchestrator.COMMIT_ATTEMPTS and state(env) == before


def test_an_unknown_outcome_is_not_retried_inside_the_request(env, monkeypatch):  # noqa: F811
    make_plan(env)
    before = state(env)
    seen = fail_state_commits(env, monkeypatch, CreateOutcomeUnknown, 1)
    assert event(env, "ev-crit-1", "critical").status_code == 503
    assert seen["n"] == 1 and state(env) == before


def test_contention_does_not_use_up_the_technical_failures_of_the_regeneration(env, monkeypatch):  # noqa: F811
    make_plan(env)
    now = tick(env)
    ev = orchestrator_event(now)
    assert orchestrator.record_glucose_event(env["store"], event=ev, bundle=fx.bundle(A), now=now).kind == "recorded"
    seen = fail_state_commits(env, monkeypatch, CreateAborted, 1, skip=1)  # commit 1 claims, commit 2 activates
    out = orchestrator.run_pending_regeneration(env["store"], patient_id=A, engine=fx.engine(), now=now)
    st = state(env)
    assert seen["failed"] == 1 and out.kind == "generated"
    assert st.episodes[0].regeneration == "succeeded" and st.episodes[0].technical_failures == 0
    assert [v.status for v in st.versions] == ["superseded", "active"]


def test_the_linked_doctor_clears_the_hold_despite_an_aborted_commit(env, monkeypatch):  # noqa: F811
    make_plan(env)
    event(env, "ev-crit-1", "critical")
    run_endpoint(env)
    event(env, "ev-crit-2", "critical")
    assert state(env).active_hold is not None
    payload = {"patient_uid": A, "decision_reference": "consult-1"}
    seen = fail_state_commits(env, monkeypatch, CreateAborted, 1)
    assert env["client"].post("/gmp/meal-plans/holds/clear", json=payload, headers=H("doctor2")).status_code == 403
    assert seen["n"] == 0 and state(env).active_hold is not None           # refused before any write
    assert env["client"].post("/gmp/meal-plans/holds/clear", json=payload, headers=H("doctor1")).status_code == 200
    assert seen["failed"] == 1 and state(env).active_hold is None and state(env).holds[-1].cleared_by == "doctor1"


def orchestrator_event(now):
    from app.gmp.meal_plans.state import GlucoseEvent
    return GlucoseEvent(event_id="ev-regen-1", patient_id=A, reading_id="rd-1", measured_at=now,
                        classification="critical", classification_source="TEST")


class _Network:
    """The test's store as if it were behind a network: every write takes a moment; -> the order and overlap."""

    def __init__(self, store, fail_day=None):
        self.store, self.fail_day, self.lock = store, fail_day, threading.Lock()
        self.now = self.most = 0
        self.finished = []

    def with_operation_timeout(self, seconds):
        return self

    def __getattr__(self, name):
        return getattr(self.store, name)

    def create(self, coll, doc_id, data):
        with self.lock:
            self.now += 1
            self.most = max(self.most, self.now)
        try:
            time.sleep(0.01)
            if coll == plan_store.DAYS and data["day_index"] == self.fail_day:
                raise CreateOutcomeUnknown("synthetic")
            return self.store.create(coll, doc_id, data)
        finally:
            with self.lock:
                self.now -= 1
                self.finished.append(coll)


def _on_network(env, **kw):  # noqa: F811
    net = _Network(env["store"], **kw)
    app.dependency_overrides[get_store] = lambda: net
    return net


def test_days_are_written_together_but_always_before_the_header_and_the_commit(env):  # noqa: F811
    net = _on_network(env)
    plan = make_plan(env, duration=30)
    assert 1 < net.most <= plan_store.PARALLEL_DAY_WRITES
    order = [c for c in net.finished if c in (plan_store.DAYS, plan_store.HEADERS, plan_store.STATES)]
    assert order == [plan_store.DAYS] * 30 + [plan_store.HEADERS, plan_store.STATES]
    assert env["client"].get("/gmp/meal-plans/active", headers=H(A)).json()["plan"] == plan


def test_one_failed_day_stops_the_attempt_and_a_repeat_completes_it(env):  # noqa: F811
    net = _on_network(env, fail_day=3)
    request = {"request_id": "req-000001", "duration_days": 90, "start_date": fx.START.isoformat(),
               "time_zone": "Asia/Bahrain"}
    assert env["client"].post("/gmp/meal-plans", json=request, headers=H(A)).status_code == 503
    assert plan_store.HEADERS not in net.finished and plan_store.STATES not in net.finished
    assert net.finished.count(plan_store.DAYS) < 90                        # the waiting writes were not started
    assert env["client"].get("/gmp/meal-plans/active", headers=H(A)).status_code == 404
    net.fail_day = None
    assert env["client"].post("/gmp/meal-plans", json=request, headers=H(A)).status_code == 201
    assert len(env["client"].get("/gmp/meal-plans/active", headers=H(A)).json()["plan"]["days"]) == 90
