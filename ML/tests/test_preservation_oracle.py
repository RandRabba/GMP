"""The decision about ONE confirmed meal (keep, change a portion, exchange a food, drop), compared with a second, separate
calculation written from the rules alone. It shares no arithmetic, filter or search with dms_ml.meal_plan. SYNTHETIC
foods, amounts, targets, rules and patients, drawn at random from fixed seeds."""
from __future__ import annotations

import random
from collections import Counter
from fractions import Fraction as F

import pytest

import meal_plan_fixtures as fx
from dms_ml.meal_plan.contracts import AllergyField
from dms_ml.meal_plan.preservation import preserve_meal
from dms_ml.meal_plan.restrictions import FoodFilter
from dms_ml.meal_plan.templates import SubstitutionRule

NAMES = list(fx.FOODS)
ALLERGENS = sorted({a for _, group in fx.FOODS.values() for a in group})
USES = ("meet_targets", "allergen", "dietary_restriction")
POLICY, CATALOGUE = fx.policy(), fx.catalogue()                       # portions 0.5 to 1.5 by 0.1, amounts in steps of 5


def stepped(amount):
    return F(5 * round(amount / 5))


def fits(items, ranges):
    total = {k: sum(F(str(fx.FOODS[n][0][i])) * a / 100 for n, a in items) for i, k in enumerate(fx.KEYS)}
    return all((r.minimum is None or total[k] >= F(str(r.minimum))) and
               (r.maximum is None or total[k] <= F(str(r.maximum))) for k, r in ranges.items())


def problems(name, allergens, vegetarian):
    return ({"allergen"} if set(fx.FOODS[name][1]) & set(allergens) else set()) | \
        ({"dietary_restriction"} if vegetarian and name not in fx.VEGETARIAN else set())


def expected(items, ranges, rules, allergens, vegetarian):
    def with_item(i, name, amount):
        return [*items[:i], (name, amount), *items[i + 1:]]
    unsafe = [i for i, (n, _) in enumerate(items) if problems(n, allergens, vegetarian)]
    if len(unsafe) > 1:
        return ("dropped",)
    where, needed = unsafe, problems(items[unsafe[0]][0], allergens, vegetarian) if unsafe else set()
    if not unsafe:
        if fits(items, ranges):
            return ("kept",)
        sizes = [abs(s - 1) for i, (n, a) in enumerate(items) for s in (F(x, 10) for x in range(5, 16))
                 if stepped(a * s) not in (0, a) and fits(with_item(i, n, stepped(a * s)), ranges)]
        if sizes:
            return "portion", min(sizes)
        where, needed = range(len(items)), {"meet_targets"}
    for i in where:
        for rule_id, old, to, ratio, uses in sorted(rules):
            amount = stepped(items[i][1] * F(str(ratio)))
            if old == items[i][0] and needed <= set(uses) and not problems(to, allergens, vegetarian) and amount > 0 \
                    and fits(with_item(i, to, amount), ranges):
                return "exchange", f"i{i + 1}", rule_id, amount
    return ("dropped",)


def decided(option):
    if option is None:
        return ("dropped",)
    if option.change is None:
        return ("kept",)
    ch = option.change
    if ch["kind"] == "portion_adjustment":
        return "portion", F(str(round(option.change_size, 6)))
    return "exchange", ch["item_id"], ch["substitution_rule_id"], F(str(ch["to_amount"]))


@pytest.mark.parametrize("seed", range(4))
def test_the_engine_and_the_separate_calculation_decide_the_same(seed):
    rnd, seen = random.Random(seed), Counter()
    for _ in range(300):
        allergens, vegetarian = tuple(sorted(rnd.sample(ALLERGENS, rnd.choice((0, 0, 1, 1, 2))))), rnd.random() < 0.35
        rules = [(f"SUB-R-{rnd.randrange(10000):04d}-{n}", *rnd.sample(NAMES, 2), rnd.choice((0.5, 0.8, 1.0, 1.2, 1.5)),
                  tuple(rnd.sample(USES, rnd.randint(1, 3)))) for n in range(60)]
        slot = rnd.choice(("breakfast", "lunch", "dinner"))
        items = [(rnd.choice(NAMES), F(5 * rnd.randint(1, 50))) for _ in range(rnd.randint(1, 4))]
        allergy = AllergyField(status="provided", source="test", **({"allergens": allergens} if allergens
                                                                  else {"confirmed_none": True}))
        patient = fx.bundle(allergies=allergy, restrictions=("vegetarian",) if vegetarian else ())
        targets = patient.nutrition_targets.target_set
        ranges = targets.per_slot[slot]
        registry = fx.registry(substitutions=[SubstitutionRule(
            rule_id=r, from_food_ref=fx.ref(a), to_food_ref=fx.ref(b), amount_ratio=q, uses=u, approval="test_only",
            meal_types=("breakfast", "lunch", "dinner"), data_use="synthetic_test", source="SYNTHETIC")
            for r, a, b, q, u in rules])
        got = decided(preserve_meal(
            fx.cmeal("rec-1", slot, [(n, float(a)) for n, a in items]), ranges, catalogue=CATALOGUE, registry=registry,
            food_filter=FoodFilter(CATALOGUE, patient, POLICY, targets.targeted_nutrients, "synthetic_test"),
            policy=POLICY, exclusions=Counter()))
        want = expected(items, ranges, rules, allergens, vegetarian)
        assert got == want, (allergens, vegetarian, slot, items)
        unsafe = any(problems(n, allergens, vegetarian) for n, _ in items)
        seen[want[0] + (" unsafe" if want[0] == "exchange" and unsafe else "")] += 1
    assert set(seen) == {"dropped", "kept", "portion", "exchange", "exchange unsafe"}                # every case occurred
