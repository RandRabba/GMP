"""POST /gmp/meal-plans/renew: after a change of the allergies, a new plan of the same length from today (project lead,
2 January 2027). Real routes, orchestrator, ML library and SQLite store; SYNTHETIC patients and foods."""
from datetime import timedelta

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import orchestrator, plan_store  # noqa: E402
from app.gmp.meal_plans.data_source import SourceInvalid  # noqa: E402
from dms_ml.meal_plan.contracts import GenerationRefusal, RefusalReason  # noqa: E402
from test_gmp_allergy_check import NONE, UNREVIEWED, active, allergic, now_has  # noqa: E402
from dms_ml.meal_plan.templates import TemplateRegistry  # noqa: E402
from test_gmp_meal_replacement import A, B, H, _critical, _engine, env, make_plan, tick  # noqa: E402, F401

MILK = allergic("milk")
TOO_FEW = allergic("milk", "sesame")          # two breakfasts are left, each allowed three times in seven days
EXTRA = fx._t("MT-T-B4", "breakfast", [("CHICKEN", 80), ("BREAD", 60), ("SALAD", 80)])


@pytest.fixture(autouse=True)
def one_more_breakfast(env):  # noqa: F811
    env["engine"]["engine"] = _engine(TemplateRegistry(registry_id="test-backend-templates", version="1.0.0",
                                                       data_use="synthetic_test", templates=(*fx.registry().templates, EXTRA)))


def renew(env, plan, rid="renew-000001", uid=A):  # noqa: F811
    return env["client"].post("/gmp/meal-plans/renew", json={"request_id": rid, "plan_id": plan["plan_id"]}, headers=H(uid))


def foods(plan):
    return {i["food_ref"].split(":")[1] for d in plan["days"] for s in d["slots"] for i in s["meal"]["items"]}


def test_a_new_plan_of_the_same_length_starts_today_without_the_allergen(env):  # noqa: F811
    old = make_plan(env)
    assert "YOGURT" in foods(old)                                # otherwise the next lines would prove nothing
    today = tick(env, days=3).date()
    now_has(env, MILK)
    assert active(env)["allergy_check"] == "changed"
    res = renew(env, old)
    assert res.status_code == 201, res.text
    new = res.json()["plan"]
    assert res.json()["allergy_check"] == "unchanged" and new["validation"]["passed"]
    assert (new["start_date"], new["duration_days"], new["time_zone"]) == (today.isoformat(), old["duration_days"], old["time_zone"])
    assert "YOGURT" not in foods(new)
    got = active(env)
    assert got["plan"] == new and got["allergy_check"] == "unchanged"
    assert env["client"].get(f"/gmp/meal-plans/{old['plan_id']}", headers=H()).json()["status"] == "superseded"


def test_today_is_the_patients_own_date(env):  # noqa: F811
    old = make_plan(env)
    now_has(env, MILK)
    env["clock"]["now"] = fx.NOW.replace(hour=22)                # 01:00 on the next day in Bahrain
    assert renew(env, old).json()["plan"]["start_date"] == (fx.NOW.date() + timedelta(days=1)).isoformat()


def test_a_refusal_names_the_missing_meal_and_the_old_plan_stays_hidden(env):  # noqa: F811
    old = make_plan(env)
    now_has(env, TOO_FEW)
    before = plan_store.load_state(env["store"], A)
    res = renew(env, old)
    assert res.status_code == 200 and res.json()["status"] == "refused" and res.json()["missing_meals"] == ["breakfast"]
    assert plan_store.load_state(env["store"], A) == before
    got = active(env)
    assert got["plan"] == old and got["allergy_check"] == "changed"                     # the app shows no meals for "changed"
    now_has(env, MILK)
    assert renew(env, old).json()["status"] == "refused"         # the stored answer of the same request
    assert renew(env, old, "renew-000002").status_code == 201    # a new request uses the allergies of now


def test_missing_allergy_information_is_no_missing_meal(env):  # noqa: F811
    old = make_plan(env)
    now_has(env, UNREVIEWED)
    body = renew(env, old).json()
    assert body["refusal"]["reasons"][0]["code"] == "allergy_information_missing" and body["missing_meals"] == []


@pytest.mark.parametrize("code,field,meals", [
    ("no_candidate_for_slot", "slot.snack_1", ["snack"]), ("no_valid_day", "slot.lunch+dinner", ["lunch", "dinner"]),
    ("no_valid_day", "slot.snack_1+snack_2", ["snack"]), ("no_valid_day", "day.3", []), ("search_limit_reached", "day.3", []),
    ("targets_missing", "nutrition_targets", [])])
def test_only_a_reason_about_a_meal_names_a_meal(code, field, meals):
    refusal = GenerationRefusal(request_id="req-000001", patient_id=A, refused_at=fx.NOW, stage="generation",
                                reasons=(RefusalReason(code=code, field=field, detail="test"),))
    assert orchestrator.missing_meals(refusal) == meals


def test_without_a_change_or_an_answer_nothing_is_made(env, monkeypatch):  # noqa: F811
    old = make_plan(env)
    before = plan_store.load_state(env["store"], A)
    assert (renew(env, old).status_code, renew(env, old).json()["status"]) == (409, "conflict")
    now_has(env, MILK)
    env["source"].unavailable = True
    assert renew(env, old).status_code == 503
    env["source"].unavailable = False

    def invalid(identity):
        raise SourceInvalid("test")
    with monkeypatch.context() as m:
        m.setattr(env["source"], "fetch_bundle", invalid)
        assert renew(env, old).status_code == 503
    assert plan_store.load_state(env["store"], A) == before
    assert renew(env, old).status_code == 201                    # none of these answers used the request id up


def test_a_repeated_request_gives_the_same_plan_also_on_the_next_day(env):  # noqa: F811
    old = make_plan(env)
    now_has(env, MILK)
    first = renew(env, old).json()["plan"]
    tick(env, days=1)
    again = renew(env, old)
    assert again.status_code == 200 and again.json()["plan"] == first
    other = make_plan(env, rid="req-000009")
    assert renew(env, other).status_code == 409                  # the same request id for another plan


def test_only_the_active_plan_of_the_patient_is_renewed(env):  # noqa: F811
    old = make_plan(env)
    make_plan(env, B, "req-of-b-01")
    now_has(env, MILK)
    now_has(env, MILK, B)
    assert renew(env, old, uid=B).status_code == 404
    newer = make_plan(env, rid="req-000002")
    assert renew(env, old).status_code == 409 and active(env)["plan"] == newer
    assert env["client"].post("/gmp/meal-plans/renew", json={"request_id": "renew-000001", "plan_id": "x"}).status_code == 401


def test_a_plan_that_became_active_meanwhile_is_not_replaced(env, monkeypatch):  # noqa: F811
    old = make_plan(env)
    now_has(env, MILK)
    real, other = orchestrator._generate, {}

    def slow(*args, **kw):
        result = real(*args, **kw)
        monkeypatch.setattr(orchestrator, "_generate", real)
        other["plan"] = make_plan(env, rid="req-000002")
        return result
    monkeypatch.setattr(orchestrator, "_generate", slow)
    res = renew(env, old)
    assert res.status_code == 409 and active(env)["plan"] == other["plan"]


def test_an_allergy_that_changes_while_the_plan_is_made_is_reported(env, monkeypatch):  # noqa: F811
    old = make_plan(env)
    now_has(env, MILK)
    real = orchestrator._generate

    def slow(*args, **kw):
        result = real(*args, **kw)
        now_has(env, allergic("milk", "eggs"))
        return result
    monkeypatch.setattr(orchestrator, "_generate", slow)
    res = renew(env, old)
    assert res.status_code == 201 and res.json()["allergy_check"] == active(env)["allergy_check"] == "changed"


def test_an_allergy_that_was_removed_also_counts_as_a_change(env):  # noqa: F811
    now_has(env, MILK)
    old = make_plan(env)
    now_has(env, NONE)
    assert renew(env, old).status_code == 201


def test_during_a_hold_no_plan_is_renewed(env):  # noqa: F811
    old = make_plan(env)
    for event in ("e1", "e2"):                                   # with unknown allergies the plan itself stays the same
        assert _critical(env, event, fx.bundle(A, allergies="unknown")).status_code == 202
    state = plan_store.load_state(env["store"], A)
    assert state.active_hold is not None and state.active_plan_id == old["plan_id"]
    now_has(env, MILK)
    res = renew(env, old)
    assert res.status_code == 409 and res.json()["status"] == "on_hold"
    assert plan_store.load_state(env["store"], A).active_plan_id == old["plan_id"]
