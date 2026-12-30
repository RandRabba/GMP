"""Food preferences order the permitted meals and decide nothing else. SYNTHETIC foods, meals, targets and patients."""
from __future__ import annotations

from dataclasses import replace

import pytest
from pydantic import ValidationError

import meal_plan_fixtures as fx
from dms_ml.meal_plan import generator
from dms_ml.meal_plan.builder import build_days
from dms_ml.meal_plan.contracts import (AllergyField, FoodPreferences, MealPlan, PatientDataBundle, make_snapshot,
                                        sha256_of)
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.policy import VarietyRules
from dms_ml.meal_plan.replacement import ReplacementInputs, relevant_patient_data_sha256, replacement_candidates

OFTEN = fx.policy(variety=VarietyRules(window_days=7, max_uses_in_window=7))


def likes(liked=(), disliked=()):
    return FoodPreferences(liked=sorted(map(fx.ref, liked)), disliked=sorted(map(fx.ref, disliked)))


def make(preferences=None, *, pol=OFTEN, **bundle):
    inputs = fx.inputs(7, bundle_kwargs={"food_preferences": preferences, **bundle}, pol=pol)
    return generate_meal_plan(**inputs, now=fx.NOW), inputs


def used(plan, slot):
    return [s.meal.template.template_id for d in plan.days for s in d.slots if s.slot_id == slot and s.meal.template]


def test_a_disliked_food_is_avoided_while_another_permitted_meal_fits():
    assert {"MT-T-LUN-FISH", "MT-T-LUN-LEN"} & set(used(make()[0], "lunch"))
    plan, _ = make(likes(disliked=["FISH", "LENTILS"]))
    assert set(used(plan, "lunch")) == {"MT-T-LUN-CHK"} and not {fx.ref("FISH"), fx.ref("LENTILS")} & set(plan.foods)


def test_fewer_disliked_foods_come_first():
    plan, _ = make(likes(disliked=["SALAD", "CHICKEN", "FISH"]))         # every lunch has salad; one has nothing else
    assert set(used(plan, "lunch")) == {"MT-T-LUN-LEN"}


def test_a_dislike_counts_more_than_variety_from_day_to_day_and_within_a_day():
    """Which of the two counts more is a product choice made here: variety limits stay, variety wishes give way."""
    plan, _ = make(likes(disliked=["BREAD_WG"]))                         # one breakfast is left without this bread
    assert used(plan, "breakfast") == ["MT-T-BRK-YOG"] * 7
    inputs = fx.inputs(7, snacks=2, bundle_kwargs={"food_preferences": likes(disliked=["APPLE", "DATES"])}, pol=OFTEN)
    first = generate_meal_plan(**inputs, now=fx.NOW).days[0]
    assert [s.meal.template.template_id for s in first.slots if s.meal_type == "snack"] == ["MT-T-SNK-YOG"] * 2


def test_the_order_of_two_meals_puts_dislikes_before_likes():
    from dms_ml.meal_plan.builder import _rank
    from dms_ml.meal_plan.portions import MealOption
    def option(key, **taste):
        return MealOption(key=key, variety_key=key, origin="new", items=(), item_nutrients=(), totals={}, **taste)
    order = [option("a", liked=1), option("b"), option("c", liked=2, disliked=1), option("d", disliked=1),
             option("e", disliked=2)]
    for day in range(1, 8):                                              # whatever the rotation of the day says
        assert [o.key for o in _rank(order[::-1], "seed", day, "snack_1")] == ["a", "b", "c", "d", "e"]


def test_a_dislike_never_refuses_a_plan_or_breaks_the_variety_rule():
    """With at most 3 uses in 7 days the disliked meals are needed: they are used, and as little as possible."""
    plan, _ = make(likes(disliked=["FISH"]), pol=fx.policy())
    assert isinstance(plan, MealPlan)
    lunches = used(plan, "lunch")
    assert lunches.count("MT-T-LUN-FISH") == 1 and max(map(lunches.count, lunches)) == 3
    everything, _ = make(likes(disliked=list(fx.FOODS)), pol=fx.policy())
    assert isinstance(everything, MealPlan)


def test_a_liked_food_comes_first_when_the_rest_is_equal():
    plan, _ = make(likes(liked=["FISH"]))
    assert used(plan, "lunch")[0] == "MT-T-LUN-FISH"
    both, _ = make(likes(liked=["RICE_WHITE"], disliked=["FISH"]))       # the same meal: the dislike counts more
    assert "MT-T-LUN-FISH" not in used(both, "lunch")


def test_a_liking_never_admits_a_food_the_patient_must_not_eat():
    allergic = AllergyField(status="provided", allergens=("fish",), source="test")
    plan, _ = make(likes(liked=["FISH"]), allergies=allergic)
    assert fx.ref("FISH") not in plan.foods
    vegetarian, _ = make(likes(liked=["CHICKEN", "FISH"]), restrictions=("vegetarian",))
    assert isinstance(vegetarian, MealPlan) and not {fx.ref("FISH"), fx.ref("CHICKEN")} & set(vegetarian.foods)


TASTES = [likes(liked=["FISH"]), likes(disliked=["FISH"]), likes(disliked=list(fx.FOODS)), likes(liked=list(fx.FOODS)),
          likes(liked=["CHICKEN", "EGG"], disliked=["RICE_WHITE", "YOGURT"])]


def choices_of_the_engine(monkeypatch, preferences, **kw):
    """(answer, the meals with their portions the engine may choose from, the targets it plans for)"""
    seen = []
    def spy(req, targets, options, **k):
        seen.append(({s: {(o.key, o.items) for o in v} for s, v in options.items()}, targets))
        return real(req, targets, options, **k)
    real = generator.build_days_with_preferences
    with monkeypatch.context() as m:
        m.setattr(generator, "build_days_with_preferences", spy)
        answer, _ = make(preferences, **kw)
    return answer, *seen[0]


def rules_broken(monkeypatch, preferences):
    """What a preference must never do, for a patient with a fish allergy: names of the broken rules."""
    allergic = dict(allergies=AllergyField(status="provided", allergens=("fish",), source="test"))
    plain, meals, targets = choices_of_the_engine(monkeypatch, None, **allergic)
    assert isinstance(plain, MealPlan)
    answer, offered, used_targets = choices_of_the_engine(monkeypatch, preferences, **allergic)
    broken = set()
    if any(i.food_ref == fx.ref("FISH") for options in offered.values() for _, items in options for i in items):
        broken.add("a food the patient must not eat is offered")
    if not isinstance(answer, MealPlan):
        broken.add("a plan is refused")
    if any(meals[s] - offered[s] for s in meals):
        broken.add("a permitted meal or portion is gone")
    if any(offered[s] - meals[s] for s in meals) or used_targets != targets:
        broken.add("a meal, a portion or a target is new")
    if isinstance(answer, MealPlan):
        planned = {(s.slot_id, i.food_ref, i.amount) for d in answer.days for s in d.slots for i in s.meal.items}
        if planned - {(s, i.food_ref, i.amount) for s, o in meals.items() for _, items in o for i in items}:
            broken.add("a planned portion is not one of the portions without preferences")
        if fx.ref("FISH") in answer.foods:
            broken.add("a food the patient must not eat is planned")
    return broken


@pytest.mark.parametrize("preferences", TASTES)
def test_a_preference_changes_no_meal_no_portion_and_no_target_and_refuses_nothing(monkeypatch, preferences):
    assert rules_broken(monkeypatch, preferences) == set()


def test_the_check_notices_a_liking_that_beats_the_allergy(monkeypatch):
    """Planted error 1: a liked food passes the food filter. It is then offered, and only the independent validator still
    stands between it and the patient: it refuses the whole plan."""
    from dms_ml.meal_plan.restrictions import FoodFilter
    real = FoodFilter._reason
    monkeypatch.setattr(FoodFilter, "_reason", lambda self, ref: None if self.bundle.food_preferences and ref in
                        self.bundle.food_preferences.liked else real(self, ref))
    assert {"a food the patient must not eat is offered", "a plan is refused"} <= \
        rules_broken(monkeypatch, likes(liked=["FISH"]))


def test_the_check_notices_a_dislike_that_excludes_a_food(monkeypatch):
    """Planted error 2: a disliked food is removed instead of coming last."""
    from dms_ml.meal_plan.restrictions import FoodFilter
    real = FoodFilter._reason
    monkeypatch.setattr(FoodFilter, "_reason", lambda self, ref: "disliked" if self.bundle.food_preferences and ref in
                        self.bundle.food_preferences.disliked else real(self, ref))
    assert "a permitted meal or portion is gone" in rules_broken(monkeypatch, likes(disliked=["EGG"]))
    assert "a plan is refused" in rules_broken(monkeypatch, likes(disliked=list(fx.FOODS)))


def test_the_patients_own_confirmed_meals_are_kept_as_before():
    meal = fx.cmeal("rec-1", "breakfast", [("EGG", 100), ("BREAD_WG", 60), ("SALAD", 80)])
    plan, _ = make(likes(disliked=["EGG"]), meals=(meal,))
    assert all(d.slots[0].meal.origin == "preserved" for d in plan.days)


def same_request_with_equal_meals(monkeypatch, disliked, **kw):
    """The same request (so the same seed), once with the preferences counting for nothing."""
    with monkeypatch.context() as m:
        m.setattr(generator, "build_days_with_preferences", lambda req, ts, options, **k: build_days(
            req, ts, {s: [replace(o, disliked=0, liked=0) for o in v] for s, v in options.items()}, **k))
        plain, _ = make(likes(disliked=disliked), **kw)
    return plain, make(likes(disliked=disliked), **kw)[0]


def own(plan):
    return {(d.day_index, s.slot_id): s.meal for d in plan.days for s in d.slots if s.meal.origin != "new"}


@pytest.mark.parametrize("dinner, disliked", [
    ([("BREAD_WHITE", 60), ("SALAD", 75), ("FISH", 150)], ["EGG"]),
    ([("EGG", 105), ("SALAD", 140), ("RICE_WHITE", 140)], ["EGG", "FISH"])])
def test_a_dislike_never_costs_the_patient_one_of_their_own_meals(monkeypatch, dinner, disliked):
    """Another breakfast can use up the day's targets, and the patient's own dinner would no longer fit."""
    plain, plan = same_request_with_equal_meals(monkeypatch, disliked, meals=(fx.cmeal("rec-1", "dinner", dinner),))
    assert own(plain) and own(plain).items() <= own(plan).items()
    def count(p):
        return sum(i.food_ref in set(map(fx.ref, disliked)) for d in p.days for s in d.slots if s.meal.origin == "new"
                   for i in s.meal.items)
    assert count(plan) < count(plain)                                             # the other meals still follow it


def test_a_preference_never_uses_up_the_search_limit_of_a_possible_plan(monkeypatch):
    meals = (fx.cmeal("rec-1", "dinner", [("RICE_BROWN", 115), ("LENTILS", 100), ("SALAD", 45)]),)
    for foods in (["APPLE"], ["EGG", "FISH"], ["HUMMUS", "DATES"], ["CHICKEN", "YOGURT"]):
        stats: dict = {}
        generate_meal_plan(**fx.inputs(7, bundle_kwargs={"meals": meals, "food_preferences": likes(disliked=foods)},
                                       pol=OFTEN), now=fx.NOW, stats=stats)       # the steps of the neutral search
        tight = OFTEN.model_copy(update={"max_search_steps": stats["search"].steps})
        plain, plan = same_request_with_equal_meals(monkeypatch, foods, meals=meals, pol=tight)
        assert isinstance(plan, MealPlan) and own(plain).items() <= own(plan).items()


def test_without_preferences_nothing_changes_not_even_a_hash():
    plan, inputs = make()
    bundle = inputs["snapshot"].bundle
    assert "food_preferences" not in bundle.model_dump() and "food_preferences" not in bundle.model_dump(mode="json")
    old = PatientDataBundle.model_validate(bundle.model_dump(mode="json"))
    assert sha256_of(old) == inputs["snapshot"].bundle_sha256 and make()[0] == plan


def test_suggested_replacements_follow_the_preferences_and_the_binding_does_not():
    plan, inputs = make()
    def view(preferences):
        bundle = inputs["snapshot"].bundle.model_copy(update={"food_preferences": preferences})
        snap = make_snapshot(bundle, request_id="test-req-0002", created_at=fx.NOW)
        inp = ReplacementInputs(plan=plan, request=inputs["request"], snapshot=snap, catalogue=inputs["catalogue"],
                                registry=inputs["registry"], policy=OFTEN, now=fx.NOW)
        return replacement_candidates(inp, day_index=1, slot_id="dinner"), relevant_patient_data_sha256(snap)
    plain, binding = view(None)
    for tid, foods in (("MT-T-DIN-CHK", ["CHICKEN"]), ("MT-T-DIN-LEN", ["LENTILS"]), ("MT-T-DIN-EGG", ["EGG"])):
        if tid not in plain:
            continue                                                                           # the current meal
        last, bound = view(likes(disliked=foods))
        first, _ = view(likes(liked=foods))
        assert (last[-1], first[0], bound) == (tid, tid, binding) and sorted(last) == sorted(first) == sorted(plain)


@pytest.mark.parametrize("wrong", [
    {}, {"liked": [fx.ref("EGG")], "disliked": [fx.ref("EGG")]}, {"liked": [fx.ref("FISH"), fx.ref("EGG")]},
    {"disliked": [fx.ref("EGG")] * 2}, {"disliked": ["fish"]}, {"liked": [f"synthetic_test:F{n:03d}" for n in range(101)]}])
def test_contradictory_or_malformed_preferences_are_refused(wrong):
    with pytest.raises(ValidationError):
        FoodPreferences(**wrong)
