"""Plans for patients with an allergy (decisions of the project lead, 2 January 2027; no professional has reviewed them).

Every candidate food counts as approved here and the rules are made up: SYNTHETIC, written nowhere. What a food may be given
for is read from the two evidence files with nothing of the engine.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import replace

import pytest

import meal_plan_fixtures as fx
from test_release import (ADDED_EVID, ALL, ALL_DEFS, ALL_EVID, CAND, EVID, PROP, REVIEWERS, ROOT, RULE, SYNTHETIC_POLICY,
                          _production_targets, settings, stated)
from test_usda_sr_legacy import FAVA, NEW, script
from dms_ml.meal_plan import catalogue as catmod, policy as polmod, release as relmod, restrictions, templates as tplmod
from dms_ml.meal_plan.allergen_evidence import combine_evidence, evidence_problems
from dms_ml.meal_plan.catalogue_candidate import combine_catalogues
from dms_ml.meal_plan.contracts import (ALLERGEN_CODES, AllergyField, ConfirmedMeal, ConfirmedMealItem, MealPlan, RestrictionsField,
                                        make_snapshot)
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.release import ReleaseRefused, build_release
from dms_ml.meal_plan.replacement import ReplacementInputs, assess_replacement
from dms_ml.meal_plan.validator import verify_meal_plan
from dms_ml.meal_plan.withdrawn import FAVA as WITHDRAWN

GLUTEN = "cereals_containing_gluten"
CASES = [*((a,) for a in ALLERGEN_CODES), ("milk", GLUTEN), ("milk", "tree_nuts")]
APPROVED = ALL.model_copy(update={"foods": tuple(f.model_copy(update={"approval_status": "approved"}) for f in ALL.foods)})
PATIENT = "synthetic-prod-patient"
STATEMENTS = [e for name in ("candidate", "additions") for e in json.loads(
    (ROOT / f"data/allergen_evidence/gmp_allergen_evidence_{name}_v1.json").read_text(encoding="utf-8"))["evidence"]]
name_of = "+".join


def said(ref, allergen):
    return {e["status"] for e in STATEMENTS if (e["food_ref"], e["allergen"]) == (ref, allergen)}


def register(monkeypatch, uses=7, evidence=ALL_EVID, over=None, definitions=ALL_DEFS, **policy):
    rel = build_release(settings(policy={**SYNTHETIC_POLICY, "variety.max_uses_in_window": uses,
                                         "require_known_restrictions": False, **policy}, **(over or {})), APPROVED, evidence, definitions, PROP)
    pin(monkeypatch, rel.catalogue, rel.registry, rel.policy)
    return rel


def pin(monkeypatch, catalogue, registry, policy):
    for made, pins, name in ((catalogue, catmod.PRODUCTION_CATALOGUES, catalogue.catalogue_id),
                             (registry, tplmod.PRODUCTION_TEMPLATE_REGISTRIES, registry.registry_id),
                             (policy, polmod.PRODUCTION_POLICIES, policy.policy_id)):
        monkeypatch.setitem(pins, name, (made.version, made.sha256))


def generate(rel, allergens=(), **fields):
    if allergens:
        fields["allergies"] = AllergyField(status="provided", allergens=allergens)
    request = fx.request(7, patient=PATIENT, data_use="production")
    bundle = fx.bundle(patient=PATIENT, target_set=_production_targets(PATIENT), **fields)
    used = dict(request=request, snapshot=make_snapshot(bundle, request_id=request.request_id, created_at=fx.NOW),
                catalogue=rel.catalogue, registry=rel.registry, policy=rel.policy)
    return generate_meal_plan(**used, now=fx.NOW), used


def foods_of(plan):
    return {i.food_ref for d in plan.days for s in d.slots for i in s.meal.items}


def missing(refusal):
    (reason,) = refusal.reasons
    assert reason.code in ("no_valid_day", "no_candidate_for_slot"), reason
    return reason.field


# ================================================================================================ the evidence
ABSENT_FOR = {"171413", "173753", "173757", "172421", "169757", "170457", "746771", "168191", "170287"}
PRESENT = {("170886", "milk"), ("2259796", "milk"), ("174915", GLUTEN), ("174916", GLUTEN), ("170287", GLUTEN), ("170189", "sesame")}


def test_the_added_foods_have_exactly_the_decided_statements():
    mine = [(e.food_ref.split(":")[1], e.allergen, e.status) for e in ADDED_EVID.evidence]
    assert {(f, a) for f, a, s in mine if s == "present"} == PRESENT
    wanted = {(f, a) for f in ABSENT_FOR for a in ALLERGEN_CODES} - PRESENT - {("168191", "sulphites")}    # dried fruit: unknown
    assert {(f, a) for f, a, s in mine if s == "absent"} == wanted and len(mine) == len(PRESENT) + len(wanted)
    for silent in ("174915", "174916", "170886", "2259796", "170189", "171477"):       # ingredients not known
        assert not [1 for f, _, s in mine if f == silent and s == "absent"]


def test_cross_contact_is_assessed_only_for_the_raw_foundation_fruit():
    assert {e.food_ref for e in ADDED_EVID.evidence if e.cross_contact != "not_assessed"} == {"usda_fdc:746771"}
    strict = build_release(settings(allergen_absence_basis="ingredient_and_cross_contact"), APPROVED, ALL_EVID, ALL_DEFS, PROP)
    assert [r for r in NEW if r != FAVA and "absent" in strict.catalogue.foods[r].allergen_status.values()] == ["usda_fdc:746771"]


def test_the_evidence_file_is_current_candidate_only_and_uses_the_existing_methods():
    assert script("build_allergen_evidence_additions").build() == ADDED_EVID
    assert ADDED_EVID.methods == EVID.methods and ADDED_EVID.status == "candidate"
    assert {x.approval for x in (*ADDED_EVID.sources, *ADDED_EVID.methods)} == {"candidate"}
    assert evidence_problems(ALL_EVID, {f.canonical_id for f in ALL.foods}) == []
    assert script("build_release").load_inputs()[1] == ALL_EVID


def test_evidence_files_that_do_not_fit_together_are_refused():
    with pytest.raises(ValueError, match="same food is in two"):
        combine_evidence(EVID, ADDED_EVID.model_copy(update={"evidence": (*ADDED_EVID.evidence, EVID.evidence[0])}))
    with pytest.raises(ValueError, match="differs between"):
        changed = ADDED_EVID.methods[0].model_copy(update={"description": "another description"})
        combine_evidence(EVID, ADDED_EVID.model_copy(update={"methods": (changed, *ADDED_EVID.methods[1:])}))
    with pytest.raises(ValueError, match="given twice"):
        combine_evidence(EVID, EVID)
    other = CAND.model_copy(update={"foods": (), "allergen_evidence": CAND.allergen_evidence[:-1] + "0"})
    with pytest.raises(ValueError, match="another version of the allergen evidence"):
        combine_catalogues(CAND, other)


# ============================================================================== 1. a plan, or the missing meal type
@pytest.mark.parametrize("uses", [7, 4])
@pytest.mark.parametrize("allergens", CASES, ids=name_of)
def test_each_allergy_gives_a_valid_seven_day_plan_without_a_present_or_unknown_food(monkeypatch, allergens, uses):
    """Once with meals that may repeat every day, once with at most 4 uses in 7 days. Both limits are made up."""
    out, used = generate(register(monkeypatch, uses=uses), allergens)
    assert isinstance(out, MealPlan) and len(out.days) == 7, getattr(out, "reasons", None)
    times = Counter(s.meal.template.template_id for d in out.days for s in d.slots)
    assert max(times.values()) <= uses
    for ref in foods_of(out):
        assert all(said(ref, a) == {"absent"} for a in allergens), ref
    assert verify_meal_plan(out, validated_at=fx.NOW, **used).passed


@pytest.mark.parametrize("allergens, uses, slot", [(("fish",), 7, "slot.lunch+dinner"), (("milk",), 4, "slot.lunch"),
                                                   (("tree_nuts",), 4, "slot.snack_1")], ids=str)
def test_when_too_few_meals_are_left_the_missing_meal_type_is_named(monkeypatch, allergens, uses, slot):
    """The same without the four meals that were added to close these gaps."""
    fewer = [d for d in ALL_DEFS if d.recipe_id not in ("RCP-0207", "RCP-0208", "RCP-0209", "SNK-0111")]
    out, _ = generate(register(monkeypatch, uses=uses, definitions=fewer), allergens)
    assert missing(out) == slot


def test_the_validator_alone_refuses_a_plan_with_an_unsafe_food(monkeypatch):
    """The plan of a patient without an allergy, checked for a patient who has one."""
    out, used = generate(register(monkeypatch))
    assert isinstance(out, MealPlan) and verify_meal_plan(out, validated_at=fx.NOW, **used).passed
    for a in ALLERGEN_CODES:
        unsafe = any(said(ref, a) != {"absent"} for ref in foods_of(out))
        bundle = used["snapshot"].bundle.model_copy(update={"allergies": AllergyField(status="provided", allergens=(a,))})
        other = {**used, "snapshot": make_snapshot(bundle, request_id=used["request"].request_id, created_at=fx.NOW)}
        failed = {c.check_id for c in verify_meal_plan(out, validated_at=fx.NOW, **other).failed}
        assert unsafe and "V13_allergy_restrictions" in failed, a


# ================================================================================================= 2. replacement
def replacements(rel, plan, bundle, day=3):
    request = fx.request(7, patient=PATIENT, data_use="production", request_id="test-rep-0001", trigger="patient_meal_replacement",
                         slot_configuration=plan.slot_configuration)
    inp = ReplacementInputs(plan=plan, request=request, catalogue=rel.catalogue, registry=rel.registry, policy=rel.policy, now=fx.NOW,
                            snapshot=make_snapshot(bundle, request_id=request.request_id, created_at=fx.NOW), new_plan_id="mp-new")
    for slot in plan.days[day - 1].slots:
        for t in rel.registry.templates:
            if slot.meal_type in t.meal_types:
                yield t, inp, assess_replacement(inp, day_index=day, slot_id=slot.slot_id, template_id=t.template_id)


@pytest.mark.parametrize("allergens", CASES, ids=name_of)
def test_no_replacement_contains_a_food_that_is_present_or_unknown(monkeypatch, allergens):
    rel = register(monkeypatch)
    plan, used = generate(rel, allergens)
    bundle, offered = used["snapshot"].bundle, 0
    for t, inp, got in replacements(rel, plan, bundle):
        safe = all(said(c.food_ref, a) == {"absent"} for c in t.components for a in allergens)
        assert safe or got.assessment.status == "unsuitable", t.template_id
        if got.plan is not None:
            offered += 1
            assert all(said(ref, a) == {"absent"} for ref in foods_of(got.plan) for a in allergens)
            assert verify_meal_plan(got.plan, request=inp.request, snapshot=inp.snapshot, catalogue=rel.catalogue, registry=rel.registry,
                                    policy=rel.policy, validated_at=fx.NOW, previous_plan=plan).passed
    assert offered                                                   # something was tested


# ================================================================================================= 3. fava beans
def test_a_release_leaves_the_withdrawn_food_and_meal_out_and_says_why():
    rel = build_release(settings(), APPROVED, ALL_EVID, ALL_DEFS, PROP)
    assert FAVA not in rel.catalogue.foods and len(rel.catalogue.foods) == 53 and len(rel.registry.templates) == 33
    assert rel.manifest["excluded_foods"] == [(FAVA, WITHDRAWN)] and rel.manifest["excluded_templates"] == [("MT-RCP-0105", WITHDRAWN)]
    assert WITHDRAWN == "withdrawn: risk in G6PD deficiency, which the app does not ask about"
    other = next(d for d in ALL_DEFS if d.recipe_id == "RCP-0107")                   # fava in any other meal is withdrawn as well
    beans = other.model_copy(update={"components": (other.components[0].model_copy(update={"food_ref": FAVA}), *other.components[1:])})
    assert build_release(settings(), APPROVED, ALL_EVID, [beans, *ALL_DEFS[:3]], PROP).excluded == [("MT-RCP-0107", WITHDRAWN)]
    with pytest.raises(ReleaseRefused, match=f"{FAVA} is not a catalogue food"):
        build_release(settings(substitutions=({**RULE, "to_food_ref": FAVA},)), APPROVED, ALL_EVID, ALL_DEFS, PROP, reviewers=REVIEWERS)


def test_the_records_and_names_of_the_withdrawn_food_and_meal_stay():
    assert FAVA in {f.canonical_id for f in ALL.foods} and "RCP-0105" in {d.recipe_id for d in ALL_DEFS}
    names = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))["arabic_names"]
    assert names[FAVA] and names["MT-RCP-0105"]
    report = json.loads((ROOT / "data/candidate_templates/gmp_template_validation_local_meals_v1.json").read_text(encoding="utf-8"))
    assert [t["recipe_id"] for t in report["templates"] if WITHDRAWN in t["review_items"]] == ["RCP-0105"]


def test_fava_is_in_no_plan_and_no_replacement(monkeypatch):
    rel = register(monkeypatch)
    for allergens in ((), *CASES):
        plan, used = generate(rel, allergens)
        if isinstance(plan, MealPlan):
            assert FAVA not in foods_of(plan)
    plan, used = generate(rel)
    for _, _, got in replacements(rel, plan, used["snapshot"].bundle):
        assert got.plan is None or FAVA not in foods_of(got.plan)


@pytest.fixture
def with_fava(monkeypatch):
    """A catalogue and meals that wrongly hold fava beans, as if the release had let them in."""
    with monkeypatch.context() as m:
        m.setattr(relmod, "WITHDRAWN_FOODS", {})
        m.setattr(relmod, "withdrawn_meal", lambda *_: None)
        rel = register(m, **{"preservation.enabled": True, "preservation.max_history_meals_per_type": 3})
    assert FAVA in rel.catalogue.foods and rel.registry.template("MT-RCP-0105")
    breakfasts = [t for t in rel.registry.templates if "breakfast" not in t.meal_types or t.template_id == "MT-RCP-0105"]
    rel.registry = rel.registry.model_copy(update={"templates": tuple(breakfasts)})
    pin(monkeypatch, rel.catalogue, rel.registry, rel.policy)
    return rel


def test_the_engine_gives_no_fava_even_when_a_catalogue_holds_it(with_fava, monkeypatch):
    eaten = ConfirmedMeal(meal_record_id="meal-fava", revision=1, meal_type="breakfast", eaten_at=fx.NOW.replace(hour=1),
                          items=(ConfirmedMealItem(food_ref=FAVA, amount=300, unit="g", portion_source="user_entered"),))
    for meals in ((), (eaten,)):                                                     # also not as the patient's own earlier meal
        out, _ = generate(with_fava, meals=meals)
        assert missing(out) == "slot.breakfast"
    monkeypatch.setattr(restrictions, "WITHDRAWN_FOODS", {})                         # the food filter forgets: the validator does not
    out, _ = generate(with_fava)
    assert out.reasons[0].code == "validation_failed" and [c.check_id for c in out.failed_checks] == ["V05_food_provenance"]


def test_a_replacement_with_fava_is_refused_even_when_a_catalogue_holds_it(with_fava, monkeypatch):
    rel = register(monkeypatch)
    plan, used = generate(rel)
    wrong = replace(rel, catalogue=with_fava.catalogue, registry=rel.registry.model_copy(update={
        "templates": (*rel.registry.templates, with_fava.registry.template("MT-RCP-0105"))}))
    pin(monkeypatch, wrong.catalogue, wrong.registry, wrong.policy)
    got = next(got for t, _, got in replacements(wrong, plan, used["snapshot"].bundle) if t.template_id == "MT-RCP-0105")
    assert got.plan is None and [(r.code, r.food_ref) for r in got.assessment.reasons] == [("ingredient_not_usable", FAVA)]


# ======================================================================================== 4. dietary restrictions
def test_the_release_form_no_longer_requires_dietary_restrictions():
    form = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
    assert form["policy"]["require_known_restrictions"] is False and "2027-01-02" in form["_basis"]["require_known_restrictions"]


def test_a_patient_without_restriction_information_gets_a_plan_that_says_so(monkeypatch):
    out, used = generate(register(monkeypatch), dietary_restrictions=RestrictionsField(status="not_collected"))
    assert isinstance(out, MealPlan) and verify_meal_plan(out, validated_at=fx.NOW, **used).passed
    assert [m.status for m in out.missing_information if m.field == "dietary_restrictions"] == ["missing"]


@pytest.mark.parametrize("source", ["patient_reported_unreviewed", "restriction_outside_supported_codes"])
def test_a_recorded_restriction_that_gmp_cannot_use_is_never_ignored(monkeypatch, source):
    """What the System Backend sends for these two: "unknown", without saying which restriction."""
    out, _ = generate(register(monkeypatch), dietary_restrictions=RestrictionsField(status="unknown", source=source))
    assert [(r.code, r.field) for r in out.reasons] == [("dietary_restrictions_unknown", "dietary_restrictions")]


def test_a_recorded_restriction_still_blocks_every_food_that_is_not_known_to_fit(monkeypatch):
    gluten_free = RestrictionsField(status="provided", items=("gluten_free",))
    out, _ = generate(register(monkeypatch), dietary_restrictions=gluten_free)       # the project states no diet for any food
    assert missing(out) == "slot.breakfast"
    fits = {f.canonical_id: {"gluten_free": "compatible"} for f in ALL.foods if f.canonical_id != FAVA
            and said(f.canonical_id, GLUTEN) == {"absent"}}                          # SYNTHETIC diet statements
    rel = register(monkeypatch, over=stated(dietary_attributes=fits))
    plan, _ = generate(rel, dietary_restrictions=gluten_free)
    usual, _ = generate(rel)
    assert isinstance(plan, MealPlan) and foods_of(plan) <= set(fits)
    assert foods_of(usual) - set(fits)                                               # without the restriction: other foods too
