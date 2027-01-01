"""allergy_check: does the patient's CURRENT allergy information still equal the information the shown plan was made from?
Real routes, orchestrator, ML library and SQLite store; SYNTHETIC patients. The plan itself is never changed here."""
import json
import logging

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import plan_store  # noqa: E402
from app.gmp.meal_plans.data_source import SourceInvalid, SourceRejected  # noqa: E402
from app.gmp.meal_plans.rate_limit import SlidingWindowLimiter, parse  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from app.store import StoreError  # noqa: E402
from dms_ml.meal_plan.contracts import AllergyField  # noqa: E402
from test_gmp_meal_replacement import A, B, H, confirm, env, make_plan, suitable  # noqa: E402, F401

NONE = AllergyField(status="provided", confirmed_none=True)
UNREVIEWED = AllergyField(status="unknown", source="patient_reported_unreviewed")


def allergic(*codes):
    return AllergyField(status="provided", allergens=codes)


def now_has(env, field, uid=A):  # noqa: F811
    env["source"].bundles[uid] = fx.bundle(uid).model_copy(update={"allergies": field})


def active(env, uid=A):  # noqa: F811
    res = env["client"].get("/gmp/meal-plans/active", headers=H(uid))
    assert res.status_code == 200, res.text
    return res.json()


@pytest.mark.parametrize("then,now,answer", [
    (NONE, NONE, "unchanged"),
    (NONE, allergic("sesame"), "changed"),                       # added
    (allergic("lupin"), NONE, "changed"),                       # removed
    (allergic("lupin"), allergic("lupin", "mustard"), "changed"),
    (allergic("lupin"), allergic("mustard"), "changed"),
    (allergic("mustard", "lupin"), allergic("lupin", "mustard"), "unchanged"),      # only the order differs
    (NONE, UNREVIEWED, "changed"),                               # entered, but not reviewed by the doctor
    (NONE, AllergyField(status="not_collected"), "changed"),
])
def test_any_difference_is_reported_and_the_plan_stays_as_it_is(env, then, now, answer):  # noqa: F811
    now_has(env, then)
    plan = make_plan(env)
    before = plan_store.load_state(env["store"], A)
    assert active(env)["allergy_check"] == "unchanged"
    now_has(env, now)
    got = active(env)
    assert got["allergy_check"] == answer and got["plan"] == plan
    assert plan_store.load_state(env["store"], A) == before


def test_information_that_did_not_change_the_allergies_is_no_change(env):  # noqa: F811
    make_plan(env)
    old = env["source"].bundles[A]
    env["source"].bundles[A] = old.model_copy(update={
        "weight": old.weight.model_copy(update={"status": "not_collected", "value": None, "measured_on": None}),
        "allergies": old.allergies.model_copy(update={"source": "another_source"})})
    assert env["source"].bundles[A] != old and active(env)["allergy_check"] == "unchanged"


@pytest.mark.parametrize("failure", ["unavailable", SourceRejected(403, "test"), SourceInvalid("test"), "other patient"])
def test_when_the_patient_data_cannot_be_read_nothing_is_called_unchanged(env, monkeypatch, failure):  # noqa: F811
    plan = make_plan(env)
    if failure == "unavailable":
        env["source"].unavailable = True
    elif failure == "other patient":                             # the same allergies, but of somebody else
        env["source"].bundles[A] = env["source"].bundles[B]
    else:
        def refuse(identity):
            raise failure
        monkeypatch.setattr(env["source"], "fetch_bundle", refuse)
    got = active(env)
    assert got["allergy_check"] == "not_checked" and got["plan"] == plan


@pytest.mark.parametrize("damage", ["missing", "altered", "store down", "another patient's"])
def test_when_the_snapshot_cannot_be_read_nothing_is_called_unchanged(env, monkeypatch, damage):  # noqa: F811
    plan = make_plan(env)
    make_plan(env, B, "req-of-b-01")
    other = plan_store.latest_snapshot(env["store"], B)
    store_type, real = type(env["store"]), type(env["store"]).get

    def get(self, coll, doc_id):
        doc = real(self, coll, doc_id)
        if coll != plan_store.SNAPSHOTS:
            return doc
        if damage == "store down":
            raise StoreError("test")
        if damage == "another patient's":
            return json.loads(other.model_dump_json())
        return None if damage == "missing" else {**doc, "bundle_sha256": "0" * 64}
    monkeypatch.setattr(store_type, "get", get)
    got = active(env)
    assert got["allergy_check"] == "not_checked" and got["plan"] == plan


def test_after_a_replacement_the_snapshot_of_the_new_plan_counts(env):  # noqa: F811
    plan = make_plan(env)
    # another allergy the whole plan is free of, so that a meal can still be replaced with the newer information
    now_has(env, allergic("lupin"))
    assert active(env)["allergy_check"] == "changed"
    _, data = suitable(env, plan)
    res = confirm(env, plan["plan_id"], data["chosen"]["assessment_id"])
    assert res.status_code == 201 and res.json()["allergy_check"] == "unchanged", res.text
    got = active(env)
    assert got["plan"] == res.json()["plan"] and got["allergy_check"] == "unchanged"
    old = env["client"].get(f"/gmp/meal-plans/{plan['plan_id']}", headers=H()).json()
    assert old["status"] == "superseded" and old["allergy_check"] == "changed"
    now_has(env, NONE)                                           # back to what the FIRST plan was made from
    assert active(env)["allergy_check"] == "changed"


@pytest.mark.parametrize("then,now", [(NONE, allergic("lupin")), (NONE, UNREVIEWED), (allergic("lupin"), NONE)])
def test_a_change_between_choosing_and_confirming_a_meal_is_caught(env, then, now):  # noqa: F811
    """The app was in the background on the replacement screen; its meal was assessed with the earlier allergies."""
    now_has(env, then)
    plan = make_plan(env)
    _, data = suitable(env, plan)
    now_has(env, now)
    res = confirm(env, plan["plan_id"], data["chosen"]["assessment_id"])
    assert res.status_code == 200 and res.json()["status"] == "refused", res.text
    assert res.json()["refusal"]["reasons"][0]["code"] == "assessment_invalid"
    got = active(env)
    assert got["plan"] == plan and got["allergy_check"] == "changed"


def test_every_answer_with_a_plan_has_the_field_also_a_repeated_request(env):  # noqa: F811
    body = {"request_id": "req-again-1", "duration_days": 7, "start_date": fx.START.isoformat(),
            "time_zone": "Asia/Bahrain"}
    first = env["client"].post("/gmp/meal-plans", json=body, headers=H())
    assert first.status_code == 201 and first.json()["allergy_check"] == "unchanged"
    now_has(env, allergic("sesame"))
    again = env["client"].post("/gmp/meal-plans", json=body, headers=H())      # the stored plan of the same request
    assert again.status_code == 200 and again.json()["plan"] == first.json()["plan"]
    assert again.json()["allergy_check"] == "changed"


def test_each_patient_is_compared_with_their_own_information_only(env, monkeypatch):  # noqa: F811
    asked, real = [], env["source"].fetch_bundle
    monkeypatch.setattr(env["source"], "fetch_bundle", lambda who: asked.append(who.uid) or real(who))
    plan = make_plan(env)
    make_plan(env, B, "req-of-b-01")
    now_has(env, allergic("sesame"), B)
    asked.clear()
    assert active(env)["allergy_check"] == "unchanged" and asked == [A]
    assert active(env, B)["allergy_check"] == "changed" and asked == [A, B]
    assert env["client"].get(f"/gmp/meal-plans/{plan['plan_id']}", headers=H(B)).status_code == 404 and asked == [A, B]


def test_over_the_limit_the_plan_is_answered_but_not_called_unchanged(env):  # noqa: F811
    plan = make_plan(env)
    limiter = SlidingWindowLimiter(parse("allergy=1/60"))
    app.dependency_overrides[r.get_rate_limiter] = lambda: limiter
    assert active(env)["allergy_check"] == "unchanged"
    calls = env["source"].calls
    got = active(env)
    assert got["allergy_check"] == "not_checked" and got["plan"] == plan and env["source"].calls == calls


def test_no_patient_data_reaches_the_log(env, caplog):  # noqa: F811
    make_plan(env)
    now_has(env, allergic("sesame"))
    caplog.clear()
    with caplog.at_level(logging.DEBUG):
        active(env)
        env["source"].unavailable = True
        active(env)
    assert not [m for m in (rec.getMessage() for rec in caplog.records) if "sesame" in m or A in m or "llerg" in m]
