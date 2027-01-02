"""Released configuration (dms_ml/meal_plan/release.py), built from the REAL candidate data with SYNTHETIC release
settings. The settings in this file are test values only - they are not the project's release (which needs the
project owner's values); nothing here is written to the repository's data or registries."""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

import meal_plan_fixtures as fx
from dms_ml.meal_plan import catalogue as catmod
from dms_ml.meal_plan import policy as polmod
from dms_ml.meal_plan import templates as tplmod
from dms_ml.meal_plan.allergen_evidence import AllergenEvidenceSet, combine_evidence
from dms_ml.meal_plan.catalogue_candidate import CandidateCatalogue, combine_catalogues
from dms_ml.meal_plan.catalogue_recipes import RecipeDefinition
from dms_ml.meal_plan.contracts import (AllergyField, MealPlan, TargetProvenance, TargetSet, make_snapshot)
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.policy_proposal import PolicyProposal
from dms_ml.meal_plan.release import ReleaseRefused, ReleaseSettings, build_release

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)
CAND = CandidateCatalogue.model_validate_json((ROOT / "data/candidate_catalogue/gmp_candidate_catalogue_v1.json")
                                              .read_text(encoding="utf-8"))
EVID = AllergenEvidenceSet.model_validate_json((ROOT / "data/allergen_evidence/gmp_allergen_evidence_candidate_v1.json")
                                               .read_text(encoding="utf-8"))
# the evidence of the foods added later has a file of its own; ALL_EVID is both, as the release tool reads them
ADDED_EVID = AllergenEvidenceSet.model_validate_json(
    (ROOT / "data/allergen_evidence/gmp_allergen_evidence_additions_v1.json").read_text(encoding="utf-8"))
ALL_EVID = combine_evidence(EVID, ADDED_EVID)
DEFS = [RecipeDefinition.model_validate(d) for d in json.loads(
    (ROOT / "data/phase3_drafts/template_definitions_draft.json").read_text(encoding="utf-8"))]
# every draft meal, as the release tool reads them: DEFS (the first 19) and the local meals added later
ALL_DEFS = DEFS + [RecipeDefinition.model_validate(d) for d in json.loads(
    (ROOT / "data/phase3_drafts/template_definitions_draft_local_meals.json").read_text(encoding="utf-8"))]
PROP = PolicyProposal.model_validate_json((ROOT / "data/candidate_policy/gmp_policy_proposal_v1.json")
                                          .read_text(encoding="utf-8"))
# every candidate food, as the release tool reads them: CAND (the first 39) and the foods added later
ALL = combine_catalogues(CAND, *(CandidateCatalogue.model_validate_json((ROOT / f"data/candidate_catalogue/{name}.json").read_text(encoding="utf-8"))
                                 for name in ("gmp_candidate_catalogue_sr_legacy_v1", "gmp_candidate_catalogue_foundation_additions_v1")))
SYNTHETIC_POLICY = {   # SYNTHETIC TEST VALUES - not the project's generation rules
    "portion.min_scale": 0.5, "portion.max_scale": 1.5, "portion.scale_step": 0.1, "portion.amount_step": 5,
    "portion.min_adjustment": 0.5, "portion.max_adjustment": 1.5, "variety.window_days": 7,
    "variety.max_uses_in_window": 4, "preservation.enabled": False, "preservation.accept_estimated_portions": False,
    "preservation.max_history_meals_per_type": 0, "eligible_diabetes_types": ["type2"], "required_patient_fields": [],
    "require_known_conditions": True, "condition_rules": {}, "require_known_medications": True,
    "medication_rule": "approved_no_rule_needed", "require_known_restrictions": True, "allow_ambiguous_basis": False,
    "max_candidates_per_slot": 8, "max_search_steps": 200000,
    "disclaimers": ["SYNTHETIC TEST PLAN. It does not replace advice from your care team."]}


SOURCE = {"name": "SYNTHETIC test source", "version": "1", "licence": "SYNTHETIC: no real data", "supplied_by": "test file"}


def stated(**entries):
    """The named entries (arabic_names / dietary_attributes) with their made-up source."""
    fields = {"arabic_names": "arabic_name_sources", "dietary_attributes": "dietary_attribute_sources"}
    return {**entries, "sources": {"synthetic": SOURCE}, **{fields[k]: dict.fromkeys(v, "synthetic") for k, v in entries.items()}}


def settings(**over):
    base = dict(release_id="synthetic-release", version="1.0.0", released_by="synthetic-release-owner", released_at=NOW,
                alternative_energy="accept", allergen_absence_basis="ingredient_level",
                include_draft_template_amounts=True, policy=SYNTHETIC_POLICY)
    base.update(over)
    return ReleaseSettings(**base)


def test_the_synthetic_test_policy_covers_exactly_the_real_settings():
    assert set(SYNTHETIC_POLICY) == {i.setting for i in PROP.items}


def test_every_missing_release_setting_is_listed_and_nothing_is_defaulted():
    with pytest.raises(ReleaseRefused) as e:
        build_release(ReleaseSettings(release_id="synthetic-release", version="1.0.0", released_by="synthetic-owner",
                                      released_at=NOW), CAND, EVID, DEFS, PROP)
    text = " | ".join(e.value.problems)
    for fragment in ("alternative_energy", "allergen_absence_basis", "include_draft_template_amounts",
                     "policy settings without a value"):
        assert fragment in text
    with pytest.raises(ReleaseRefused, match="policy values invalid"):
        build_release(settings(policy={**SYNTHETIC_POLICY, "portion.min_scale": 7}), CAND, EVID, DEFS, PROP)


@pytest.mark.parametrize("basis", ["none", "ingredient_level", "ingredient_and_cross_contact"])
def test_allergen_status_follows_only_the_evidence_admitted_by_the_release(basis):
    rel = build_release(settings(allergen_absence_basis=basis), CAND, EVID, DEFS, PROP)
    by_method = {}
    for e in EVID.evidence:
        if e.status == "absent":
            by_method.setdefault(e.food_ref, set()).add(e.method_id)
    presence = {(e.food_ref, e.allergen) for e in EVID.evidence if e.status == "present"}
    for ref, food in rel.catalogue.foods.items():
        for g, st in food.allergen_status.items():
            if (ref, g) in presence:
                assert st == "present"
            elif basis == "none":
                assert st == "unknown"
            elif basis == "ingredient_and_cross_contact":
                fresh = "single-commodity-absence-v1" in by_method.get(ref, set())
                assert st == ("absent" if fresh else "unknown")          # AL-2 / processed: cross-contact unknown
            else:
                assert st == ("absent" if ref in by_method else "unknown")
    processed = [f.canonical_id for f in CAND.foods if f.composition == "processed_or_multi_ingredient"]
    assert processed and all(s in ("present", "unknown") for r in processed
                             for s in rel.catalogue.foods[r].allergen_status.values())   # never "absent"


def test_excluded_alternative_energy_stays_missing_and_drafts_follow_the_setting():
    accept = build_release(settings(), CAND, EVID, DEFS, PROP)
    exclude = build_release(settings(alternative_energy="exclude", include_draft_template_amounts=False),
                            CAND, EVID, DEFS, PROP)
    flagged = [f.canonical_id for f in CAND.foods if f.nutrients["energy_kcal"].needs_acceptance]
    assert len(flagged) == 18
    for ref in flagged:
        assert accept.catalogue.foods[ref].nutrients["energy_kcal"].state == "reported"
        assert exclude.catalogue.foods[ref].nutrients["energy_kcal"].state == "not_reported"   # never 0
    assert any(r == "draft_reference_amounts_not_released" for _, r in exclude.excluded)
    assert len(exclude.registry.templates) < len(accept.registry.templates)
    assert accept.policy.approval.status == "released" and accept.manifest["settings"]["alternative_energy"] == "accept"


# --------------------------------------------------------------------- optional parts: Arabic names, substitutions
WALNUTS, BREAD = (next(f.canonical_id for f in CAND.foods if f.name_en.lower().startswith(n))
                        for n in ("nuts, walnuts", "bread"))
REVIEWERS = {"synthetic-reviewer": "SYNTHETIC: exists only in this test"}
RULE = dict(rule_id="SUB-SYN-WALNUT-BREAD", from_food_ref=WALNUTS, to_food_ref=BREAD, amount_ratio=1.2,
            meal_types=("breakfast",), source="SYNTHETIC test rule", reviewed_by="synthetic-reviewer",
            reviewed_at="2026-12-28")


def test_a_release_carries_exactly_the_arabic_names_it_states_and_reports_the_missing_ones():
    plain = build_release(settings(), CAND, EVID, DEFS, PROP)
    tid = plain.registry.templates[0].template_id
    named = build_release(settings(**stated(arabic_names={BREAD: "خبز تجريبي", tid: "وجبة تجريبية"})), CAND, EVID, DEFS, PROP)
    assert named.catalogue.foods[BREAD].name_ar == "خبز تجريبي" and named.registry.template(tid).name_ar == "وجبة تجريبية"
    assert all(f.name_ar is None for r, f in named.catalogue.foods.items() if r != BREAD)            # never invented
    foods, templates = len(plain.catalogue.foods), len(plain.registry.templates)
    assert plain.manifest["without_arabic_name"] == {"foods": foods, "templates": templates}
    assert named.manifest["without_arabic_name"] == {"foods": foods - 1, "templates": templates - 1}
    assert named.registry.sha256 != plain.registry.sha256                                            # pinned content
    assert all(f.nutrients == plain.catalogue.foods[r].nutrients for r, f in named.catalogue.foods.items())


def test_a_drafts_own_arabic_name_is_not_released_unless_the_release_states_it():
    first = DEFS[0].model_copy(update={"name_ar": "ترجمة غير مراجعة"})
    rel = build_release(settings(), CAND, EVID, [first, *DEFS[1:]], PROP)
    assert rel.registry.template(first.template_id).name_ar is None


@pytest.mark.parametrize("names, fragment", [
    ({"usda_fdc:1": "خبز"}, "not a catalogue food or meal template"), ({BREAD: "Bread"}, "not an Arabic name"),
    ({BREAD: " "}, "not an Arabic name"), ({BREAD: "خ" * 121}, "at most 120"), ({BREAD: "جرعة دواء"}, "medication language")])
def test_a_wrong_arabic_name_refuses_the_release(names, fragment):
    with pytest.raises(ReleaseRefused, match=fragment):
        build_release(settings(**stated(arabic_names=names)), CAND, EVID, DEFS, PROP)


# -------------------------------------------------------------------- where names and dietary attributes come from
PRESENT = {a: next(e.food_ref for e in EVID.evidence if e.allergen == a and e.status == "present")
           for a in ("milk", "eggs", "fish", "cereals_containing_gluten", "tree_nuts")}


def test_the_sources_of_names_and_attributes_are_listed_and_change_no_released_content():
    entries = stated(arabic_names={BREAD: "خبز تجريبي"}, dietary_attributes={WALNUTS: {"vegan": "compatible"},
                                                                             BREAD: {"gluten_free": "incompatible"}})
    rel = build_release(settings(**entries), CAND, EVID, DEFS, PROP)
    assert rel.manifest["sources"] == {"synthetic": {**SOURCE, "dietary_attributes": 2, "arabic_names": 1}}
    assert rel.catalogue.foods[WALNUTS].dietary_attributes == {"vegan": "compatible", "vegetarian": "unknown",
                                                               "gluten_free": "unknown", "lactose_free": "unknown"}
    assert build_release(settings(), CAND, EVID, DEFS, PROP).manifest["sources"] == {}
    other = {**entries, "sources": {"synthetic": {**SOURCE, "version": "2"}}}
    assert build_release(settings(**other), CAND, EVID, DEFS, PROP).catalogue.sha256 == rel.catalogue.sha256


@pytest.mark.parametrize("change, fragment", [
    ({"arabic_name_sources": {}}, "arabic_names .*: no source is stated"),
    ({"dietary_attribute_sources": {}}, "dietary_attributes .*: no source is stated"),
    ({"sources": {}}, "'synthetic' is not one of the release's sources"),
    ({"arabic_name_sources": {BREAD: "synthetic", WALNUTS: "synthetic"}}, "a source is stated but no entry")])
def test_a_name_or_attribute_without_its_source_refuses_the_release(change, fragment):
    entries = stated(arabic_names={BREAD: "خبز تجريبي"}, dietary_attributes={WALNUTS: {"vegan": "compatible"}})
    with pytest.raises(ReleaseRefused, match=fragment):
        build_release(settings(**{**entries, **change}), CAND, EVID, DEFS, PROP)


@pytest.mark.parametrize("field", ["name", "version", "licence", "supplied_by"])
def test_a_source_states_its_version_licence_and_supplier(field):
    for source in ({k: v for k, v in SOURCE.items() if k != field}, {**SOURCE, field: ""}):
        with pytest.raises(ValueError, match=field):
            settings(sources={"synthetic": source})


@pytest.mark.parametrize("allergen, restriction, refused", [
    ("milk", "vegan", True), ("eggs", "vegan", True), ("fish", "vegan", True), ("fish", "vegetarian", True),
    ("cereals_containing_gluten", "gluten_free", True), ("milk", "vegetarian", False), ("eggs", "vegetarian", False),
    ("milk", "lactose_free", False), ("tree_nuts", "vegan", False)])
def test_an_attribute_that_the_allergen_evidence_contradicts_refuses_the_release(allergen, restriction, refused):
    entries = stated(dietary_attributes={PRESENT[allergen]: {restriction: "compatible"}})
    if refused:
        with pytest.raises(ReleaseRefused, match=f"contradicts the evidence that {allergen} is present"):
            build_release(settings(**entries), CAND, EVID, DEFS, PROP)
    else:
        assert build_release(settings(**entries), CAND, EVID, DEFS, PROP)
    build_release(settings(**stated(dietary_attributes={PRESENT[allergen]: {restriction: "incompatible"}})),
                  CAND, EVID, DEFS, PROP)


def test_vegan_but_not_vegetarian_refuses_the_release():
    entries = stated(dietary_attributes={WALNUTS: {"vegan": "compatible", "vegetarian": "incompatible"}})
    with pytest.raises(ReleaseRefused, match="cannot be incompatible with a vegetarian diet"):
        build_release(settings(**entries), CAND, EVID, DEFS, PROP)


def test_a_reviewed_substitution_rule_is_released_and_listed():
    rel = build_release(settings(substitutions=(RULE,)), CAND, EVID, DEFS, PROP, reviewers=REVIEWERS)
    (rule,) = rel.registry.usable_substitutions()
    assert (rule.rule_id, rule.to_food_ref, rule.review.reviewed_by) == (RULE["rule_id"], BREAD, "synthetic-reviewer")
    assert rel.manifest["registry"]["substitutions"] == [RULE["rule_id"]]
    assert build_release(settings(), CAND, EVID, DEFS, PROP).registry.substitutions == ()            # none by default


def test_a_released_rule_replaces_an_unsuitable_food_only_when_the_release_file_says_so():
    def released(**extra):
        rel = build_release(settings(substitutions=({**RULE, **extra},)), CAND, EVID, DEFS, PROP, reviewers=REVIEWERS)
        return rel.registry.usable_substitutions()[0]
    assert released().uses == ("meet_targets",)
    assert released(uses=("allergen",)).uses == ("allergen",)
    with pytest.raises(ReleaseRefused, match="invalid rule"):
        released(uses=("always",))


def test_no_substitution_rule_can_be_released_while_no_reviewer_is_registered():
    with pytest.raises(ReleaseRefused, match="is not registered"):
        build_release(settings(substitutions=(RULE,)), CAND, EVID, DEFS, PROP)


@pytest.mark.parametrize("change, fragment", [
    ({"to_food_ref": "usda_fdc:1"}, "usda_fdc:1 is not a catalogue food"), ({"to_food_ref": WALNUTS}, "changes the food"),
    ({"reviewed_by": "test-reviewer"}, "test reviewer"), ({"amount_ratio": 0}, "greater than 0"),
    ({"meal_types": ()}, "at least 1"), ({"source": ""}, "at least 1 character")])
def test_a_wrong_substitution_rule_refuses_the_release(change, fragment):
    with pytest.raises(ReleaseRefused, match=fragment):
        build_release(settings(substitutions=({**RULE, **change},)), CAND, EVID, DEFS, PROP, reviewers=REVIEWERS)
    with pytest.raises(ReleaseRefused, match="listed more than once"):
        build_release(settings(substitutions=(RULE, RULE)), CAND, EVID, DEFS, PROP, reviewers=REVIEWERS)


def _production_targets(patient):
    R = fx.R
    per_slot = {"breakfast": {"energy_kcal": R(250, 500), "carbohydrate_g": R(20, 70)},
                "lunch": {"energy_kcal": R(300, 750), "carbohydrate_g": R(25, 90)},
                "dinner": {"energy_kcal": R(300, 750), "carbohydrate_g": R(25, 90)},
                "snack_1": {"energy_kcal": R(50, 300), "carbohydrate_g": R(5, 45)}}
    prov = TargetProvenance(kind="clinician_entered", supplied_by="dr-synthetic", supplier_role="clinician",
                            source="SYNTHETIC entered targets", recorded_at=NOW, approval_status="pending_approval")
    return TargetSet(target_set_id="synthetic-prod-targets", version="1.0.0", patient_id=patient,
                     data_use="production", effective_from=date(2026, 12, 1),
                     daily={"energy_kcal": R(1000, 2300), "carbohydrate_g": R(90, 300)}, per_slot=per_slot,
                     provenance=prov)


def test_a_released_configuration_generates_a_production_plan_without_any_approval(monkeypatch):
    rel = build_release(settings(), CAND, EVID, DEFS, PROP)
    cat, reg, pol = rel.catalogue, rel.registry, rel.policy
    monkeypatch.setitem(catmod.PRODUCTION_CATALOGUES, cat.catalogue_id, (cat.version, cat.sha256))
    monkeypatch.setitem(tplmod.PRODUCTION_TEMPLATE_REGISTRIES, reg.registry_id, (reg.version, reg.sha256))
    monkeypatch.setitem(polmod.PRODUCTION_POLICIES, pol.policy_id, (pol.version, pol.sha256))
    patient = "synthetic-prod-patient"
    results = {}
    for allergy in (None, AllergyField(status="provided", allergens=("peanuts",))):
        kw = {"target_set": _production_targets(patient)}
        if allergy:
            kw["allergies"] = allergy
        b = fx.bundle(patient=patient, **kw)
        req = fx.request(7, patient=patient, data_use="production")
        plan = generate_meal_plan(request=req, snapshot=make_snapshot(b, request_id=req.request_id, created_at=fx.NOW),
                                  catalogue=cat, registry=reg, policy=pol, now=fx.NOW)
        results[bool(allergy)] = plan
    plain = results[False]
    assert isinstance(plain, MealPlan), getattr(plain, "reasons", None)
    assert plain.validation.passed and len(plain.days) == 7
    allergic = results[True]
    if isinstance(allergic, MealPlan):              # only foods whose peanut status is "absent"
        used = {it.food_ref for d in allergic.days for s in d.slots for it in s.meal.items}
        assert all(cat.foods[r].allergen_status["peanuts"] == "absent" for r in used)
        assert allergic.validation.passed
    else:                                           # with too few peanut-absent meals the refusal is explicit
        assert allergic.reasons


def test_without_the_release_registry_entry_production_is_still_refused():
    rel = build_release(settings(), CAND, EVID, DEFS, PROP)
    patient = "synthetic-prod-patient"
    b = fx.bundle(patient=patient, target_set=_production_targets(patient))
    req = fx.request(7, patient=patient, data_use="production")
    r = generate_meal_plan(request=req, snapshot=make_snapshot(b, request_id=req.request_id, created_at=fx.NOW),
                           catalogue=rel.catalogue, registry=rel.registry, policy=rel.policy, now=fx.NOW)
    assert not isinstance(r, MealPlan) and r.reasons[0].code == "policy_not_approved"   # (code kept for the API)


def test_the_release_command_refuses_the_repository_settings_and_writes_a_complete_release(tmp_path, capsys):
    import sys as _sys
    _sys.path.insert(0, str(ROOT / "scripts"))
    import build_release as cli
    repo_settings = ROOT / "data/release/gmp_release_settings_v1.json"
    assert cli.main([str(repo_settings), str(tmp_path / "never")]) == 1          # undecided values: refused
    assert not (tmp_path / "never").exists()
    full = json.loads(repo_settings.read_text(encoding="utf-8"))
    full.update(released_by="synthetic-release-owner", released_at="2026-12-28T12:00:00Z",
                alternative_energy="accept", allergen_absence_basis="ingredient_level",
                include_draft_template_amounts=True, policy=SYNTHETIC_POLICY)
    f = tmp_path / "settings.json"
    f.write_text(json.dumps(full), encoding="utf-8")
    capsys.readouterr()
    assert cli.main([str(f), str(tmp_path / "rel")]) == 0
    out = json.loads(capsys.readouterr().out)
    m = json.loads((tmp_path / "rel" / "release_manifest.json").read_text(encoding="utf-8"))
    cat = catmod.FoodCatalogue.model_validate_json((tmp_path / "rel" / "catalogue.json").read_text(encoding="utf-8"))
    assert cat.sha256 == m["catalogue"]["sha256"] == out["backend_environment"]["DMS_GMP_CATALOGUE_SHA256"]
    pol = polmod.GenerationPolicy.model_validate_json((tmp_path / "rel" / "policy.json").read_text(encoding="utf-8"))
    assert pol.sha256 == m["policy"]["sha256"] and pol.approval.status == "released"
    with pytest.raises(FileExistsError):                                          # never overwrite a release
        cli.main([str(f), str(tmp_path / "rel")])


# --------------------------------------------------------------------- the release tool with a wrongly filled-in form
@pytest.mark.parametrize("change, message", [
    ({"version": "1"}, "version:"), ({"released_by": 7}, "released_by:"), ({"extra": 1}, "extra:"),
    ({"released_at": "2026-12-28"}, "released_at:"), ({"released_at": "2099-01-01T00:00:00Z"}, "released_at is in the future"),
    ({"include_draft_template_amounts": "yes"}, "include_draft_template_amounts:"),
    ({"policy": {"portion.min_scale": True}}, "portion.min_scale:"),
    ({"policy": {"require_known_conditions": 1}}, "require_known_conditions:"),
    ({"policy": {"disclaimers": "text"}}, "disclaimers:"),             # was split into one-letter disclaimers
    ({"policy": {"eligible_diabetes_types": "type1"}}, "eligible_diabetes_types:"),
    ({"policy": {"required_patient_fields": ["weigth"]}}, "required_patient_fields.0:")])
def test_the_release_tool_names_every_wrong_setting_and_writes_nothing(change, message, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_release_script", ROOT / "scripts/build_release.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    raw = settings().model_dump(mode="json")
    policy = {**raw["policy"], **change.get("policy", {})}
    (tmp_path / "s.json").write_text(json.dumps({**raw, **change, "policy": policy}), encoding="utf-8")
    assert tool.main([str(tmp_path / "s.json"), str(tmp_path / "out")]) == 1
    assert not (tmp_path / "out").exists()
    refused = json.loads(capsys.readouterr().out)["refused"]
    assert any(message in p for p in refused), refused
