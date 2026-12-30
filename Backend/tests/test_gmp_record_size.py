"""A patient's record is ONE Firestore document (at most 1 MiB) that grows with every plan. Plans started by the patient
stop early enough that a critical reading, its one regeneration, a hold and a clearance can always be stored.
SYNTHETIC data only."""
from __future__ import annotations

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from app.gmp.meal_plans import plan_store  # noqa: E402
from app.gmp.meal_plans.state import MAX_PROCESSED_EVENTS, ProcessedEvent  # noqa: E402
from test_gmp_meal_plans import A, B, H, body, env, event, make_plan, tick  # noqa: E402,F401

FIRESTORE_LIMIT = 1024 * 1024


def fill(env):                                                                                       # noqa: F811
    """Patient A gets a real plan; then earlier versions and a full list of glucose events are added to the record."""
    make_plan(env)
    store = env["store"]
    st = plan_store.load_state(store, A)
    last, now = st.active_version, st.updated_at
    per_plan = 420
    n = plan_store.MAX_RECORD_BYTES // per_plan + 50
    ids = [f"mp-req-older-{i:06d}-0123456789" for i in range(n)] + [last.plan_id]
    old = [last.model_copy(update={"plan_id": ids[i], "version_number": i + 1, "request_id": f"req-older-{i:06d}",
                                   "status": "superseded", "superseded_at": now, "superseded_by": ids[i + 1]})
           for i in range(n)]
    events = [ProcessedEvent(event_id=f"reading-{i:028d}", classification="normal", outcome="recorded", at=now)
              for i in range(MAX_PROCESSED_EVENTS)]
    full = type(st).model_validate(st.model_copy(update={
        "revision": st.revision + 1, "processed_events": tuple(events),
        "versions": (*old, last.model_copy(update={"version_number": n + 1}))}).model_dump())
    return plan_store.commit_state(store, st, full)


def test_a_full_record_stops_new_plans_but_never_the_critical_path(env, caplog):                     # noqa: F811
    st = fill(env)
    before = plan_store.record_bytes(st)
    assert plan_store.MAX_RECORD_BYTES < before < FIRESTORE_LIMIT - 100_000
    offers = env["client"].post(f"/gmp/meal-plans/{st.active_plan_id}/replacements/options", headers=H(A),
                                json={"day_index": 1, "slot_id": "lunch"}).json()["alternatives"]
    calls = env["source"].calls
    tries = [("/gmp/meal-plans", body("req-one-more"))]
    tries += [(f"/gmp/meal-plans/{st.active_plan_id}/replacements",
               {"request_id": "swap-one-more", "assessment_id": o["assessment_id"]}) for o in offers[:1]]
    assert len(tries) == 2
    for url, content in tries:
        res = env["client"].post(url, json=content, headers=H(A))
        assert res.status_code == 503 and "history is full" in res.json()["detail"]
    assert plan_store.load_state(env["store"], A) == st and env["source"].calls == calls
    assert "plan history is full" in caplog.text and A not in caplog.text
    # the same request that already has a plan is still answered, and other patients are not affected
    assert env["client"].post("/gmp/meal-plans", json=body(), headers=H(A)).status_code == 200
    make_plan(env, uid=B, rid="req-other-1")

    assert event(env, "ev-1", "critical").json()["action"] == "episode_opened"
    st = plan_store.load_state(env["store"], A)
    assert st.active_version.trigger == "critical_glucose_regeneration"
    assert event(env, "ev-2", "critical").json()["action"] == "hold_set"
    tick(env)
    res = env["client"].post("/gmp/meal-plans/holds/clear", headers=H("doctor1"),
                             json={"patient_uid": A, "decision_reference": "SYNTHETIC"})
    assert res.status_code == 200
    assert plan_store.record_bytes(plan_store.load_state(env["store"], A)) - before < 5_000


def test_the_size_follows_the_rules_of_firestore():
    # https://firebase.google.com/docs/firestore/storage-size: text = UTF-8 bytes + 1, number = 8, true/false/null = 1
    assert plan_store.stored_bytes({"ab": "x", "n": 5, "f": 1.5, "t": True, "z": None, "l": ["\u0639", {"k": 1}]}) == \
        (3 + 2) + (2 + 8) + (2 + 8) + (2 + 1) + (2 + 1) + (2 + 3 + 2 + 8)
