"""A confirmed meal with ONE food the patient must not eat: the food may be exchanged only under a rule that states this
use. SYNTHETIC foods, rules, targets and patients; no such rule is approved for the project."""
from __future__ import annotations

import copy

import pytest
from pydantic import ValidationError

import meal_plan_fixtures as fx
from dms_ml.meal_plan.contracts import AllergyField, MealChange, MealPlan, MealPlanDraft, allergen_verdict
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.policy import VarietyRules
from dms_ml.meal_plan.templates import SubstitutionRule
from dms_ml.meal_plan.validator import validate_plan

FISH_LUNCH = [("FISH", 120), ("RICE_BROWN", 150), ("SALAD", 100)]
NO_FISH = AllergyField(status="provided", allergens=("fish",), source="test")
OFTEN = fx.policy(variety=VarietyRules(window_days=7, max_uses_in_window=7))


def rule(a, b, *, uses=("allergen",), ratio=1.0, meals=("lunch",), rid=None, **kw):
    return SubstitutionRule(**{**dict(rule_id=rid or f"SUB-T-{a}-{b}".replace("_", "-"), from_food_ref=fx.ref(a),
                                      to_food_ref=fx.ref(b), amount_ratio=ratio, meal_types=meals, uses=uses,
                                      approval="test_only", data_use="synthetic_test", source="SYNTHETIC"), **kw})


def make(items, rules, *, allergies=NO_FISH, cat=None, **patient):
    inputs = fx.inputs(7, bundle_kwargs={"meals": (fx.cmeal("rec-lunch-1", "lunch", items),), "allergies": allergies,
                                         **patient}, reg=fx.registry(substitutions=rules), pol=OFTEN, cat=cat)
    plan = generate_meal_plan(**inputs, now=fx.NOW)
    assert isinstance(plan, MealPlan), plan
    return plan, inputs


def own(plan):
    return [s.meal for d in plan.days for s in d.slots if s.meal.source_meal is not None]


def dropped(plan):
    return {e.reason_code for e in plan.exclusions_summary if e.reason_code.startswith("confirmed_meal_")}


def test_the_one_food_with_the_patients_allergen_is_exchanged_and_the_plan_is_validated():
    plan, inputs = make(FISH_LUNCH, [rule("FISH", "CHICKEN")])
    assert own(plan) and fx.ref("FISH") not in plan.foods
    for meal in own(plan):
        ch = meal.change
        assert (meal.origin, ch.kind, ch.item_id) == ("modified", "ingredient_substitution", "i1")
        assert (ch.from_food_ref, ch.to_food_ref, ch.to_amount) == (fx.ref("FISH"), fx.ref("CHICKEN"), 120)
        assert ch.substitution_rule_id == "SUB-T-FISH-CHICKEN" and ch.fixes == ("food:contains_patient_allergen",)
        assert [(i.food_ref, i.amount) for i in meal.items[1:]] == [(fx.ref(n), a) for n, a in FISH_LUNCH[1:]]
        assert set(meal.target_check.values()) <= {"within", "not_targeted"}
    original = inputs["snapshot"].bundle.confirmed_meals.items[0]
    assert original.items[0].food_ref == fx.ref("FISH")                                        # history is not changed


def test_a_dietary_restriction_is_handled_the_same_way():
    everyday = AllergyField(status="provided", confirmed_none=True, source="test")
    items = [("CHICKEN", 120), ("RICE_BROWN", 150), ("SALAD", 100)]
    plan, _ = make(items, [rule("CHICKEN", "LENTILS", ratio=1.2, uses=("dietary_restriction",))], allergies=everyday, restrictions=("vegetarian",))
    assert own(plan) and {m.change.fixes for m in own(plan)} == {("food:restriction_not_confirmed_vegetarian",)}


def test_a_food_with_both_problems_needs_a_rule_for_both():
    """Fish for a vegetarian with a fish allergy: a permission for one reason does not answer the other."""
    for uses, kept in ((("allergen",), False), (("dietary_restriction",), False),
                       (("allergen", "dietary_restriction"), True)):
        plan, inputs = make([("FISH", 150), ("RICE_BROWN", 120), ("SALAD", 100)],
                            [rule("FISH", "LENTILS", uses=uses, ratio=1.2)], restrictions=("vegetarian",))
        assert bool(own(plan)) is kept
        if not kept:
            continue
        assert {m.change.fixes for m in own(plan)} == {("food:contains_patient_allergen",
                                                        "food:restriction_not_confirmed_vegetarian")}
        half = fx.registry(substitutions=[rule("FISH", "LENTILS", uses=("allergen",), ratio=1.2)])
        assert "does not state this use" in judge(plan, inputs, registry=half)["V21_preservation"]


@pytest.mark.parametrize("uses", [None, ("meet_targets",), ("dietary_restriction",), ("meet_targets", "dietary_restriction")])
def test_a_rule_that_does_not_state_the_use_never_replaces_an_unsuitable_food(uses):
    r = rule("FISH", "CHICKEN") if uses else None
    rules = [r.model_copy(update={"uses": uses})] if r else []
    plan, _ = make(FISH_LUNCH, rules)
    assert not own(plan) and dropped(plan) == {"confirmed_meal_contains_patient_allergen"}


def test_a_rule_for_unsuitable_foods_only_is_not_used_to_meet_targets():
    items = [("CHICKEN", 100), ("BREAD_WHITE", 80)]                          # allowed, but too little fibre at dinner
    everyday = AllergyField(status="provided", confirmed_none=True, source="test")
    for uses, used in ((("allergen",), False), (("meet_targets", "allergen"), True)):
        inputs = fx.inputs(7, bundle_kwargs={"meals": (fx.cmeal("r", "dinner", items),), "allergies": everyday},
                           reg=fx.registry(substitutions=[rule("BREAD_WHITE", "BREAD_WG", uses=uses,
                                                               meals=("dinner",))]))
        assert bool(own(generate_meal_plan(**inputs, now=fx.NOW))) is used


@pytest.mark.parametrize("case, items, rules, cat", [
    ("the new food has the allergen too", FISH_LUNCH, [rule("FISH", "FISH_CAKE")],
     fx.catalogue([fx.food("FISH_CAKE", (165, 0, 31, 3.6, 0), ("fish",))])),
    ("the new food is not usable", FISH_LUNCH, [rule("FISH", "BROKEN")], None),
    ("the new food is not in the catalogue", FISH_LUNCH, [rule("FISH", "NOWHERE")], None),
    ("two unsuitable items", [("FISH", 80), ("FISH", 80), ("RICE_BROWN", 150)], [rule("FISH", "CHICKEN")], None),
    ("another meal type", FISH_LUNCH, [rule("FISH", "CHICKEN", meals=("dinner",))], None),
    ("the targets are missed", FISH_LUNCH, [rule("FISH", "DATES")], None),
    ("the amount rounds to nothing", [("FISH", 10), ("RICE_BROWN", 200), ("LENTILS", 120)],
     [rule("FISH", "CHICKEN", ratio=0.1)], None)])
def test_otherwise_the_whole_meal_is_dropped_as_before(case, items, rules, cat):
    plan, _ = make(items, rules, cat=cat)
    assert not own(plan), case
    assert dropped(plan) == {"confirmed_meal_contains_patient_allergen"}
    assert fx.ref("FISH") not in plan.foods


def test_an_unusable_or_unknown_food_is_not_a_reason_to_exchange():
    for name, reason in (("BROKEN", "food_unusable"), ("NOWHERE", "food_not_in_catalogue")):
        plan, _ = make([(name, 100), ("RICE_BROWN", 200)], [rule(name, "CHICKEN")])
        assert not own(plan) and dropped(plan) == {f"confirmed_meal_{reason}"}


def test_unconfirmed_allergies_are_never_answered_by_an_exchange():
    inputs = fx.inputs(7, bundle_kwargs={"meals": (fx.cmeal("r", "lunch", FISH_LUNCH),),
                                         "allergies": AllergyField(status="unknown", source="test")},
                       reg=fx.registry(substitutions=[rule("FISH", "CHICKEN")]))
    assert not isinstance(generate_meal_plan(**inputs, now=fx.NOW), MealPlan)


@pytest.mark.parametrize("allergen", sorted({a for _, group in fx.FOODS.values() for a in group}))
def test_no_plan_ever_contains_the_allergen_whatever_the_rules_say(allergen):
    """Rules from every food to every other food, for every allergen of the test catalogue."""
    rules = [rule(a, b, uses=("meet_targets", "allergen"), meals=("breakfast", "lunch", "dinner", "snack"))
             for a in fx.FOODS for b in fx.FOODS if a != b]
    meals = tuple(fx.cmeal(f"r-{t}-{n}", t, items, day=1 + n) for t in ("breakfast", "lunch", "dinner", "snack")
                  for n, items in enumerate([[(f, 100), ("SALAD", 80), ("RICE_BROWN", 100)] for f in fx.FOODS]))
    patient = AllergyField(status="provided", allergens=(allergen,), source="test")
    inputs = fx.inputs(7, bundle_kwargs={"meals": meals, "allergies": patient},
                       reg=fx.registry(substitutions=rules), pol=OFTEN)
    plan = generate_meal_plan(**inputs, now=fx.NOW)
    assert isinstance(plan, MealPlan)
    assert all(allergen_verdict(f, (allergen,)) is None for f in plan.foods.values())
    assert generate_meal_plan(**inputs, now=fx.NOW) == plan                                              # repeatable


# ------------------------------------------------------------------------- the independent check of a finished plan
def judge(plan, inputs, mutate=None, **over):
    data = copy.deepcopy(plan.model_dump(mode="json"))
    data.pop("validation")
    if mutate:
        for d in data["days"]:
            for s in d["slots"]:
                if s["meal"]["change"]:
                    mutate(s["meal"])
    report = validate_plan(MealPlanDraft.model_validate(data), validated_at=fx.NOW, **{**inputs, **over})
    return {c.check_id: c.detail for c in report.failed}


def test_the_validator_accepts_the_exchange_only_under_a_rule_with_this_use():
    plan, inputs = make(FISH_LUNCH, [rule("FISH", "CHICKEN")])
    assert judge(plan, inputs) == {}
    failed = judge(plan, inputs, registry=fx.registry(substitutions=[rule("FISH", "CHICKEN", uses=("meet_targets",))]))
    assert "does not state this use" in failed["V21_preservation"]


@pytest.mark.parametrize("fixes", [[], ["energy_kcal:below"], ["food:allergen_unknown_for_patient"]])
def test_the_validator_recomputes_why_the_food_was_exchanged(fixes):
    plan, inputs = make(FISH_LUNCH, [rule("FISH", "CHICKEN")])
    assert "recorded reason" in judge(plan, inputs, lambda m: m["change"].update(fixes=fixes))["V21_preservation"]


def test_the_validator_rejects_an_exchange_that_leaves_the_unsuitable_food():
    """A plan whose changed item is another one: the food with the allergen is still in the meal."""
    everyday = AllergyField(status="provided", confirmed_none=True, source="test")
    white = [("FISH", 100), ("BREAD_WHITE", 80)]
    inputs = fx.inputs(7, bundle_kwargs={"meals": (fx.cmeal("r", "dinner", white),), "allergies": everyday},
                       reg=fx.registry(substitutions=[rule("BREAD_WHITE", "BREAD_WG", meals=("dinner",),
                                                           uses=("meet_targets", "allergen"))]))
    plan = generate_meal_plan(**inputs, now=fx.NOW)
    assert own(plan)
    snap = inputs["snapshot"]
    allergic = snap.model_copy(update={"bundle": snap.bundle.model_copy(update={"allergies": NO_FISH})})
    failed = judge(plan, inputs, snapshot=allergic)
    assert "V13_allergy_restrictions" in failed and "not the one unsuitable food" in failed["V21_preservation"]


# --------------------------------------------------------------------------------------------------- the contracts
def test_a_rule_names_each_use_once_and_old_rules_keep_their_hash():
    assert "uses" not in rule("FISH", "CHICKEN", uses=("meet_targets",)).model_dump()
    assert rule("FISH", "CHICKEN").model_dump()["uses"] == ("allergen",)
    for wrong in ((), ("allergen", "allergen"), ("anything",)):
        with pytest.raises(ValidationError):
            rule("FISH", "CHICKEN", uses=wrong)


def test_a_portion_change_can_never_claim_to_solve_an_unsuitable_food():
    base = dict(kind="portion_adjustment", item_id="i1", from_food_ref=fx.ref("FISH"), to_food_ref=fx.ref("FISH"),
                from_amount=100, to_amount=50, unit="g", nutrient_effect={})
    assert MealChange(**base, fixes=("energy_kcal:above",))
    for fixes in (("food:contains_patient_allergen",), ("food:anything",)):
        with pytest.raises(ValidationError):
            MealChange(**base, fixes=fixes)
