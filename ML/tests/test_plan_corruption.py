"""One value of a finished, valid plan is changed at a time: the contract or the independent validator must notice.
SYNTHETIC foods, meals, targets and patient. The values are chosen at random from fixed seeds."""
from __future__ import annotations

import copy
import random
from functools import lru_cache

import pytest
from pydantic import ValidationError

import meal_plan_fixtures as fx
from dms_ml.meal_plan.contracts import MealPlan, MealPlanDraft
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.validator import validate_plan

#: Descriptions around the plan. The validator does not recompute them; the content hash protects them once stored.
DESCRIPTIVE = {"plan_id", "created_at", "generated_at", "exclusions_summary", "missing_information", "schema_version"}


@lru_cache
def valid():
    meals = (fx.cmeal("rec-1", "breakfast", [("EGG", 100), ("BREAD_WG", 60), ("SALAD", 80)]),
             fx.cmeal("rec-2", "lunch", [("CHICKEN", 60), ("RICE_WHITE", 80)], day=11),
             fx.cmeal("rec-3", "dinner", [("CHICKEN", 100), ("BREAD_WHITE", 80)], day=12))
    inputs = fx.inputs(7, bundle_kwargs={"meals": meals})
    plan = generate_meal_plan(**inputs, now=fx.NOW)
    assert isinstance(plan, MealPlan)
    assert {s.meal.origin for d in plan.days for s in d.slots} == {"new", "modified", "preserved"}
    data = plan.model_dump(mode="json")
    data.pop("validation")
    return data, inputs


def places(value, path=()):
    """Every value, list and object of the plan with its path."""
    yield path, value
    items = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, inner in items:
        if key not in DESCRIPTIVE:
            yield from places(inner, (*path, key))


def changed(value, rnd):
    if isinstance(value, dict):
        gone = rnd.choice([k for k in value if k not in DESCRIPTIVE] or [None])
        return {k: v for k, v in value.items() if k != gone}
    if isinstance(value, list):
        return value[1:] if rnd.random() < 0.5 else [*value, *value[-1:]]
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return rnd.choice((value + 1, value - 1, value * 1.001 if value else 0.001))
    if value is None:
        return rnd.choice((0, "x"))
    if value.startswith("synthetic_test:"):
        return next(fx.ref(n) for n in rnd.sample(list(fx.FOODS), 2) if fx.ref(n) != value)
    return {"new": "preserved", "preserved": "modified", "modified": "preserved", "within": "below",
            "not_targeted": "within"}.get(value, value + "x")


def accepted(data, inputs):
    try:
        draft = MealPlanDraft.model_validate(data)
    except ValidationError:
        return False
    return draft.model_dump(mode="json") != valid()[0] and validate_plan(draft, validated_at=fx.NOW, **inputs).passed


@pytest.mark.parametrize("seed", range(4))
def test_no_single_changed_value_passes(seed):
    data, inputs = valid()
    rnd = random.Random(seed)
    for path, value in rnd.sample(list(places(data)), 120):
        other = copy.deepcopy(data)
        if not path:
            other = changed(value, rnd)
        else:
            spot = other
            for key in path[:-1]:
                spot = spot[key]
            spot[path[-1]] = changed(value, rnd)
        assert not accepted(other, inputs), (path, value)


def test_the_recorded_effect_of_a_change_is_complete():
    """Every nutrient whose value is known before and after the change is listed."""
    data, inputs = valid()
    for d, day in enumerate(data["days"]):
        for s, slot in enumerate(day["slots"]):
            for nutrient in (slot["meal"]["change"] or {}).get("nutrient_effect", {}):
                other = copy.deepcopy(data)
                del other["days"][d]["slots"][s]["meal"]["change"]["nutrient_effect"][nutrient]
                assert not accepted(other, inputs), (d, s, nutrient)
