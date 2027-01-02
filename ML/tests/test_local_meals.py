"""The fifteen LOCAL MEALS the project lead chose on 2027-01-02: unreviewed drafts. RCP-0105 is withdrawn (fava beans).

The amounts are compared with the USDA household measures and the totals with a calculation that uses nothing of GMP.
Every approval, patient and release in this file is SYNTHETIC and is written nowhere.
"""
from __future__ import annotations

import hashlib
import json
from fractions import Fraction

import pytest

import meal_plan_fixtures as fx
from test_release import ALL, ALL_DEFS, ALL_EVID, CAND, DEFS, EVID, PROP, ROOT, SYNTHETIC_POLICY, _production_targets, settings
from test_usda_sr_legacy import FAVA, NEW, foods_of, script, with_synthetic_approval
from dms_ml.meal_plan import catalogue as catmod, policy as polmod, templates as tplmod
from dms_ml.meal_plan.contracts import ALLERGEN_CODES, NUTRIENT_KEYS, AllergyField, MealPlan, make_snapshot
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.release import build_release
from dms_ml.meal_plan.template_candidate import validate_definitions
from dms_ml.meal_plan.validator import verify_meal_plan
from dms_ml.meal_plan.withdrawn import FAVA as WITHDRAWN

LOCAL = [d for d in ALL_DEFS if d not in DEFS]
OFFERED = [d for d in LOCAL if d.recipe_id != "RCP-0105"]
WITH_NEW = [d for d in OFFERED if any(c.food_ref in NEW for c in d.components)]      # RCP-0109 and SNK-0111: only earlier foods
DRAFT = None                                            # USDA publishes no household measure: the amount is a draft
TOMATO = (170457, 123, 'medium whole (2-3/5" dia)', 1)
YOGURT = (170886, 113, "container (4 oz)", 1)           # USDA states this measure with the amount 0.5 and 113 g
OIL = (171413, 4.5, "tsp", 1)
WHITE_PITA = (174915, 60, 'pita, large (6-1/2" dia)', 1)
CUCUMBER = (2346406, 50, DRAFT, 1)
# meal -> type (or types), then per component: FDC id, grams, the USDA measure it comes from, how many of that measure
EXPECTED = {
    "RCP-0105": ("breakfast", (173753, 85, "cup", 0.5), OIL, TOMATO, WHITE_PITA),
    "RCP-0106": ("breakfast", (2259796, 30, DRAFT, 1), (174916, 64, 'pita, large (6-1/2" dia)', 1), TOMATO, CUCUMBER),
    "RCP-0107": ("breakfast", (173757, 164, "cup", 1), OIL, TOMATO, CUCUMBER),
    "RCP-0108": ("breakfast", (748967, 100.6, "whole without shell", 2), (2346403, 150, DRAFT, 1), TOMATO),
    "RCP-0109": ("breakfast", (2346396, 40, DRAFT, 1), (1105314, 115, "Peeled", 1), (2346394, 14, DRAFT, 1)),
    "RCP-0205": ("lunch", (171477, 86, "breast, bone and skin removed", 1), (169757, 158, "cup", 1), YOGURT, CUCUMBER),
    "RCP-0206": ("lunch", (172421, 99, "cup", 0.5), (170287, 182, "cup", 1), OIL, YOGURT, TOMATO),
    "RCP-0207": (("lunch", "dinner"), (173757, 164, "cup", 1), (169757, 79, "cup", 0.5), TOMATO, OIL),
    "RCP-0208": (("lunch", "dinner"), (172421, 198, "cup", 1), (2346403, 100, DRAFT, 1), (2258587, 50, DRAFT, 1), OIL),
    "RCP-0209": (("lunch", "dinner"), (173757, 164, "cup", 1), (2346403, 100, DRAFT, 1), (1999632, 50, DRAFT, 1), OIL),
    "RCP-0305": ("dinner", (173757, 82, "cup", 0.5), (170189, 15, "tbsp", 1), OIL, WHITE_PITA),
    "SNK-0108": ("snack", (168191, 24, "date, pitted", 1), YOGURT),
    "SNK-0109": ("snack", (746771, 140, '2-7/8" dia', 1), (2346394, 14, DRAFT, 1)),
    "SNK-0110": ("snack", (746771, 140, '2-7/8" dia', 1), (168191, 24, "date, pitted", 1)),
    "SNK-0111": ("snack", (746770, 160, "cubes", 1), (2346409, 100, DRAFT, 1)),
}
IDS = sorted(EXPECTED)
NUMBERS = {"energy_kcal": ("208", "958"), "carbohydrate_g": ("205",), "protein_g": ("203",), "fat_g": ("204",), "fiber_g": ("291",)}


def read(path):
    return json.loads((ROOT / "data" / path).read_text(encoding="utf-8"))


RECORDS = {f["fdc_id"]: f for name in ("usda_foundation/usda_fdc_foundation_2026-10-29", "usda_sr_legacy/usda_fdc_sr_legacy_2018-04")
           for f in read(f"{name}.source.json")["foods"]}
REPORT = read("candidate_templates/gmp_template_validation_local_meals_v1.json")


def usda_total(recipe_id, key):
    """From the USDA records and the table above only. None = at least one food has no published value."""
    total = Fraction(0)
    for fdc, grams, *_ in EXPECTED[recipe_id][1:]:
        published = {v["nutrient_number"]: v["amount"] for v in RECORDS[fdc]["values"]}
        amount = next((published[n] for n in NUMBERS[key] if published.get(n) is not None), None)
        if amount is None:
            return None
        total += Fraction(str(amount)) * Fraction(str(grams)) / 100
    return float(total)


# ================================================================================================= the drafts
def test_the_meals_are_the_chosen_ones_and_every_amount_has_its_source():
    assert [d.recipe_id for d in LOCAL] == IDS and len(ALL_DEFS) == 34
    for d in LOCAL:
        kind, *parts = EXPECTED[d.recipe_id]
        assert d.meal_types == ((kind,) if isinstance(kind, str) else kind)
        assert [(c.food_ref, c.quantity, c.unit) for c in d.components] == [(f"usda_fdc:{i}", g, "g") for i, g, *_ in parts]
        for c, (fdc, grams, measure, times) in zip(d.components, parts):
            if measure is DRAFT:
                assert not RECORDS[fdc]["portions"] and c.quantity_source.startswith("PROPOSED DRAFT amount")
                continue
            (weight,) = {p["gram_weight"] for p in RECORDS[fdc]["portions"] if p["modifier"] == measure}
            assert weight * times == pytest.approx(grams) and c.quantity_source.startswith("usda: ")
            assert f"{weight:g} g" in c.quantity_source and "PROPOSED DRAFT" not in c.quantity_source


def test_nothing_is_reviewed_and_the_text_says_what_is_not_included():
    for d in LOCAL:
        assert (d.status, d.reviewed, d.approved, d.serving, d.name_ar) == ("needs_review", None, None, None, None)
        assert d.categories and all(c.status == "proposed" and c.reviewed_by is None for c in d.categories)
        assert "Lemon, garlic and added salt are not included." in d.method_text
        assert any("PROPOSED DRAFT" in s and "not clinically approved" in s for s in d.sources)
        if "usda_fdc:171413" in {c.food_ref for c in d.components}:
            assert "olive oil added uncooked" in d.method_text


@pytest.mark.parametrize("recipe_id", IDS)
def test_the_totals_equal_an_independent_calculation_from_the_usda_values(recipe_id):
    t = next(t for t in REPORT["templates"] if t["recipe_id"] == recipe_id)
    page = next(s for s in script("food_meal_worksheet").sheets() if s.name == "Meals")
    row = next(r for r in page.rows if r[0] == f"MT-{recipe_id}")
    shown = dict(zip(NUTRIENT_KEYS, row[page.columns.index("Energy (kcal)"):]))
    for key in NUTRIENT_KEYS:
        want = usda_total(recipe_id, key)
        assert t["reference_totals_complete"][key] == (want is not None)
        if want is None:
            assert t["reference_totals"][key] is None and shown[key] == "not reported"
        else:
            assert t["reference_totals"][key] == pytest.approx(want, abs=0.0051) and shown[key] == pytest.approx(want, abs=0.051)


def test_a_fibre_value_that_usda_does_not_publish_leaves_the_total_incomplete():
    missing = {(i, k) for i in IDS for k in NUTRIENT_KEYS if usda_total(i, k) is None}
    assert missing == {(i, "fiber_g") for i in ("RCP-0106", "RCP-0107", "RCP-0108", "RCP-0109", "RCP-0205",
                                               "RCP-0208", "RCP-0209", "SNK-0111")}


def test_the_validation_file_is_current_and_no_id_is_used_twice():
    assert json.loads(json.dumps(validate_definitions(LOCAL, ALL))) == REPORT
    every = validate_definitions(ALL_DEFS, ALL)
    assert (len(every["templates"]), every["problems"], every["duplicate_ids"], every["approved"]) == (34, 0, [], 0)
    assert validate_definitions([*ALL_DEFS, LOCAL[0]], ALL)["duplicate_ids"] == ["RCP-0105"]


def test_the_30_earlier_meals_are_unchanged():
    digest = lambda x: hashlib.sha256(json.dumps(x, ensure_ascii=False, sort_keys=True,                    # noqa: E731
                                                 separators=(",", ":")).encode("utf-8")).hexdigest()
    content = lambda path: digest(read(path))                                                              # noqa: E731
    earlier = [d for d in read("phase3_drafts/template_definitions_draft_local_meals.json")
               if d["recipe_id"] not in ("RCP-0207", "RCP-0208", "RCP-0209", "SNK-0111")]
    assert len(earlier) == 11 and digest(earlier) == "a906dad6e4ee51d6977b29ed443a709571aea11e83c3b217ab223d8e49bb99ee"
    assert len(DEFS) == 19
    assert content("phase3_drafts/template_definitions_draft.json") == "bf4e7bd8dc47d62a51e90adceb9243cef03e3278af83a3bdbf79788dad305540"
    assert content("candidate_templates/gmp_template_validation_v1.json") == "334e4f978a60328acaa82a40fb6dfc7cfe12fb0f819498312ee331fa8d05b063"


def test_every_tool_reads_all_34_meals():
    wanted = [d.template_id for d in ALL_DEFS]
    assert [d.template_id for d in script("build_release").load_inputs()[2]] == wanted
    sheets = {s.name: s for s in script("food_meal_worksheet").sheets()}
    assert [r[0] for r in sheets["Meals"].rows] == wanted and {r[0] for r in sheets["Meal quantities"].rows} == set(wanted)
    assert [r[0] for r in sheets["Arabic names"].rows if r[1] == "meal"] == wanted
    builder = script("build_readiness_packages")
    defs, cat = (builder.build()[n] for n in (2, 4))
    local, every = builder.build_local_meals(defs, cat, builder.build_additions())
    assert json.loads(json.dumps(local)) == REPORT and {t["template_id"] for t in every["templates"]} == set(wanted)
    assert all(f"`{i}`" in builder.doc_templates(every, PROP) for i in wanted)
    assert "phase3_drafts/template_definitions_draft_local_meals.json" in experiment()["inputs_sha256"]


def experiment():
    pf = script("plan_feasibility")
    x = {k: v for k, v in read("experiments/feasibility_example_v1.json").items() if not k.startswith("_")}
    x["vary"] = {"portion.max_scale": [1.5], "variety.max_uses_in_window": [7]}
    x["cases"].update(energy_kcal=[1600], carbohydrate_percent_of_energy=[45], tolerance_percent=[20], meal_shares=x["cases"]["meal_shares"][:1])
    return pf.evaluate(x)


# ================================================================================================= the release
def test_no_meal_with_an_unreviewed_food_is_released_today_and_the_others_stay_the_same():
    """RCP-0109 and SNK-0111 use only foods of the first 39, so they follow the release settings like the first 19 drafts."""
    follow = {"MT-RCP-0109", "MT-SNK-0111"}
    before, after = (build_release(settings(), ALL, ALL_EVID, d, PROP) for d in (DEFS, ALL_DEFS))
    assert after.catalogue == before.catalogue
    assert [t for t in after.registry.templates if t.template_id not in follow] == list(before.registry.templates)
    assert {t: r.split(":")[0] for t, r in after.excluded} == \
        {**{d.template_id: "food_not_in_release" for d in WITH_NEW}, "MT-RCP-0105": "withdrawn"}
    strict = build_release(settings(include_draft_template_amounts=False), ALL, ALL_EVID, ALL_DEFS, PROP)
    assert follow <= {t.template_id for t in after.registry.templates}
    assert {(t, "draft_reference_amounts_not_released") for t in follow} <= set(strict.excluded)


@pytest.mark.parametrize("d, ref", [(d, c.food_ref) for d in OFFERED for c in d.components if c.food_ref in NEW],
                         ids=lambda x: getattr(x, "recipe_id", x))
def test_one_food_without_an_approved_review_keeps_the_meal_out(d, ref):
    rel = build_release(settings(), with_synthetic_approval(*(x for x in NEW if x != ref)), ALL_EVID, ALL_DEFS, PROP)
    assert (d.template_id, f"food_not_in_release:{ref}") in rel.excluded
    assert d.template_id not in {t.template_id for t in rel.registry.templates}


# ==================================================================================================== the plans
def plan_from(monkeypatch, definitions, allergen=None, evidence=ALL_EVID):
    """Seven days for a synthetic patient, as if the review of every food were approved. -> plan, and what it was made from"""
    rel = build_release(settings(policy={**SYNTHETIC_POLICY, "variety.max_uses_in_window": 7}), with_synthetic_approval(*NEW),
                        evidence, definitions, PROP)
    assert {t for t, _ in rel.excluded} <= {"MT-RCP-0105"}
    for made, pins, name in ((rel.catalogue, catmod.PRODUCTION_CATALOGUES, rel.catalogue.catalogue_id),
                             (rel.registry, tplmod.PRODUCTION_TEMPLATE_REGISTRIES, rel.registry.registry_id),
                             (rel.policy, polmod.PRODUCTION_POLICIES, rel.policy.policy_id)):
        monkeypatch.setitem(pins, name, (made.version, made.sha256))
    patient = "synthetic-prod-patient"
    given = {"allergies": AllergyField(status="provided", allergens=(allergen,))} if allergen else {}
    request = fx.request(7, patient=patient, data_use="production")
    bundle = fx.bundle(patient=patient, target_set=_production_targets(patient), **given)
    used = dict(request=request, snapshot=make_snapshot(bundle, request_id=request.request_id, created_at=fx.NOW),
                catalogue=rel.catalogue, registry=rel.registry, policy=rel.policy)
    return generate_meal_plan(**used, now=fx.NOW), used


def only(d):
    """The first 19 meals, and this local meal as the only one of its (first) type."""
    return [d, *(x for x in DEFS if d.meal_types[0] not in x.meal_types)]


def meals_of(plan):
    return [s.meal for day in plan.days for s in day.slots]


@pytest.mark.parametrize("d", OFFERED, ids=lambda d: d.recipe_id)
def test_a_seven_day_plan_with_the_meal_passes_the_independent_validator(monkeypatch, d):
    plan, used = plan_from(monkeypatch, only(d))
    assert isinstance(plan, MealPlan), getattr(plan, "reasons", None)
    mine = [m for m in meals_of(plan) if m.template.template_id == d.template_id]
    assert len(plan.days) == len(mine) == 7
    report = verify_meal_plan(plan, validated_at=fx.NOW, **used)
    assert report.passed, report
    complete = usda_total(d.recipe_id, "fiber_g") is not None
    assert all(m.totals["fiber_g"].exact == complete for m in mine)                  # incomplete stays incomplete, also in a plan


def test_all_33_offered_meals_together_give_a_valid_seven_day_plan_with_local_meals(monkeypatch):
    plan, used = plan_from(monkeypatch, ALL_DEFS)
    assert isinstance(plan, MealPlan) and len(plan.days) == 7 and len(used["registry"].templates) == 33
    assert {m.template.template_id for m in meals_of(plan)} & {d.template_id for d in LOCAL}
    assert verify_meal_plan(plan, validated_at=fx.NOW, **used).passed


@pytest.mark.parametrize("d", WITH_NEW, ids=lambda d: d.recipe_id)
def test_a_patient_with_any_allergy_never_receives_the_meal_while_allergens_are_unknown(monkeypatch, d):
    for allergen in ALLERGEN_CODES:
        plan, _ = plan_from(monkeypatch, only(d), allergen, EVID)                          # the same meals that gave a plan above
        assert not isinstance(plan, MealPlan) and plan.reasons, allergen


@pytest.mark.parametrize("allergen", ALLERGEN_CODES)
def test_among_all_meals_a_patient_with_an_allergy_gets_no_food_with_unknown_allergens(monkeypatch, allergen):
    """EVID holds no evidence for the added foods. What happens with their evidence: test_allergy_plans.py."""
    plan, _ = plan_from(monkeypatch, ALL_DEFS, allergen, EVID)
    assert plan.reasons if not isinstance(plan, MealPlan) else not foods_of(plan) & set(NEW)
