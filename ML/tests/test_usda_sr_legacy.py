"""The 15 CANDIDATE foods added after the first 39: 13 from USDA SR Legacy (April 2018), a second source beside Foundation
Foods, and 2 from Foundation itself. All are unreviewed.

Real USDA values, compared here with a hand-checked table and, when the official zip is available
(DMS_USDA_SR_LEGACY_ZIP), with the zip itself. Every approval in this file is SYNTHETIC and is written nowhere.
"""
from __future__ import annotations

import copy
import csv
import hashlib
import importlib
import io
import json
import sys
import zipfile

import pytest

import meal_plan_fixtures as fx
from test_food_catalogue import approve, complete_review
from test_gmp_usda_demo import ZIP, needs_zip
from test_release import ADDED_EVID, ALL, ALL_EVID, CAND, DEFS, EVID, PROP, REVIEWERS, ROOT, RULE, SYNTHETIC_POLICY, _production_targets, settings
from dms_ml.meal_plan import catalogue as catmod, policy as polmod, templates as tplmod
from dms_ml.meal_plan import catalogue_review as cr
from dms_ml.meal_plan.catalogue_candidate import (CandidateCatalogue, build_candidate_catalogue, combine_catalogues,
                                                  validate_candidate_catalogue)
from dms_ml.meal_plan.catalogue_check import check_published
from dms_ml.meal_plan.catalogue_publish import publish
from dms_ml.meal_plan.catalogue_source_usda import (NOT_UPDATED_FLAG, USDA_FOUNDATION, USDA_FOUNDATION_PATH, USDA_SR_LEGACY,
                                                    USDA_SR_LEGACY_PATH, UsdaSourceError, combine_sources,
                                                    load_usda_candidate_sources, load_usda_foundation_source,
                                                    load_usda_sr_legacy_source)
from dms_ml.meal_plan.contracts import ALLERGEN_CODES, NUTRIENT_KEYS, AllergyField, MealPlan, make_snapshot
from dms_ml.meal_plan.generator import generate_meal_plan
from dms_ml.meal_plan.release import FIRST_FOODS, ReleaseRefused, build_release
from dms_ml.meal_plan.restrictions import FoodFilter
from dms_ml.meal_plan.withdrawn import FAVA as WITHDRAWN

# FDC id -> description, then per 100 g: energy 208, carbohydrate 205, protein 203, fat 204, fibre 291, each with the
# derivation code as published (None = USDA states none)
EXPECTED = {
    174915: ("Bread, pita, white, enriched", (275, "NC"), (55.7, "NC"), (9.1, None), (1.2, None), (2.2, None)),
    174916: ("Bread, pita, whole-wheat", (262, "NC"), (55.89, "NC"), (9.8, None), (1.71, "NR"), (6.1, "NR")),
    171413: ("Oil, olive, salad or cooking", (884, "NC"), (0, "NC"), (0, "A"), (100, "O"), (0, None)),
    173753: ("Broadbeans (fava beans), mature seeds, cooked, boiled, without salt",
             (110, "NC"), (19.65, "NC"), (7.6, None), (0.4, None), (5.4, None)),
    173757: ("Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt",
             (164, "NC"), (27.42, "NC"), (8.86, None), (2.59, None), (7.6, None)),
    172421: ("Lentils, mature seeds, cooked, boiled, without salt", (116, "NC"), (20.13, "NC"), (9.02, None), (0.38, None), (7.9, None)),
    170287: ("Bulgur, cooked", (83, "NC"), (18.58, "NC"), (3.08, None), (0.24, None), (4.5, None)),
    169757: ("Rice, white, long-grain, regular, unenriched, cooked without salt",
             (130, "NC"), (28.17, "NC"), (2.69, None), (0.28, None), (0.4, None)),
    170886: ("Yogurt, plain, low fat", (63, "NC"), (7.04, "NC"), (5.25, None), (1.55, None), (0, None)),
    171477: ("Chicken, broilers or fryers, breast, meat only, cooked, roasted",
             (165, "NC"), (0, "Z"), (31.02, None), (3.57, None), (0, "Z")),
    170189: ("Seeds, sesame butter, tahini, from roasted and toasted kernels (most common type)",
             (595, "NC"), (21.19, "NC"), (17, None), (53.76, None), (9.3, None)),
    168191: ("Dates, medjool", (277, "NC"), (74.97, "NC"), (1.81, "A"), (0.15, "A"), (6.7, "A")),
    170457: ("Tomatoes, red, ripe, raw, year round average", (18, "NC"), (3.89, "NC"), (0.88, "JO"), (0.2, "JO"), (1.2, "JA")),
}
FETA, ORANGE = "usda_fdc:2259796", "usda_fdc:746771"
PITA, LENTILS = "usda_fdc:174915", "usda_fdc:172421"
DOC = json.loads(USDA_SR_LEGACY_PATH.read_text(encoding="utf-8"))
SR = CandidateCatalogue.model_validate_json((ROOT / "data/candidate_catalogue/gmp_candidate_catalogue_sr_legacy_v1.json")
                                            .read_text(encoding="utf-8"))
ADDITIONS = CandidateCatalogue.model_validate_json(
    (ROOT / "data/candidate_catalogue/gmp_candidate_catalogue_foundation_additions_v1.json").read_text(encoding="utf-8"))
ADDED = (*SR.foods, *ADDITIONS.foods)
NEW = [f.canonical_id for f in ADDED]
FAVA = "usda_fdc:173753"                                 # withdrawn: test_allergy_plans.py
OFFERED = [x for x in NEW if x != FAVA]


def reviews_of(name):
    return [cr.FoodReview.model_validate(r) for r in json.loads((ROOT / f"data/phase3_drafts/{name}.json").read_text(encoding="utf-8"))]


DRAFTS, ADDITION_DRAFTS = reviews_of("food_reviews_draft_sr_legacy"), reviews_of("food_reviews_draft_foundation_additions")


@pytest.fixture(scope="module")
def sr():
    return load_usda_sr_legacy_source()


@pytest.fixture(scope="module")
def foundation():
    return load_usda_foundation_source()


def script(name):
    if (folder := str(ROOT / "scripts")) not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module(name)


def load_changed(tmp_path, change, load=load_usda_sr_legacy_source):
    """A changed source whose hash was recomputed: only the checks after the hash are left."""
    doc = copy.deepcopy(DOC)
    change(doc)
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    content = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return load(path, expected_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest())


def value(doc, fdc_id, number):
    food = next(f for f in doc["foods"] if f["fdc_id"] == fdc_id)
    return food, next(v for v in food["values"] if v["nutrient_number"] == number)


# ==================================================================================================== the source
def test_every_selected_record_has_the_published_values_and_derivation_codes(sr):
    assert set(sr) == {f"usda_fdc:{i}" for i in EXPECTED}
    for fdc, (name, *values) in EXPECTED.items():
        rec = sr[f"usda_fdc:{fdc}"]
        assert (rec.name_en, rec.basis_amount, rec.basis_unit, rec.usda_release) == (name, 100, "g", USDA_SR_LEGACY)
        for key, (amount, code) in zip(("energy_kcal", "carbohydrate_g", "protein_g", "fat_g", "fiber_g"), values):
            n, s = rec.engine_nutrients()[key], rec.engine_sources[key]
            assert (n.state, n.value, s.derivation_code) == ("reported", amount, code), (name, key)
        assert rec.engine_sources["energy_kcal"].nutrient_number == "208"            # the energy rule is unchanged


@needs_zip
def test_the_source_rebuilds_identically_from_the_official_zip(tmp_path):
    out = tmp_path / "s.json"
    assert script("build_usda_sr_legacy_source").main(["--zip", str(ZIP), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == DOC


@needs_zip
def test_every_published_value_of_every_record_is_verbatim_from_the_official_zip():
    """Read here with nothing of the builder: no value is missing, added, changed or relabelled."""
    z = zipfile.ZipFile(ZIP)
    rows = lambda n: csv.DictReader(io.TextIOWrapper(z.open(f"FoodData_Central_sr_legacy_food_csv_2018-04/{n}"),  # noqa: E731
                                                     encoding="utf-8"))
    nutrient = {r["id"]: r for r in rows("nutrient.csv")}
    code = {r["id"]: r["code"] for r in rows("food_nutrient_derivation.csv")} | {"": None}
    want = {i: [] for i in EXPECTED}
    for r in rows("food_nutrient.csv"):
        if int(r["fdc_id"]) in want:
            n = nutrient[r["nutrient_id"]]
            want[int(r["fdc_id"])].append((n["nutrient_nbr"], n["unit_name"], float(r["amount"]), code[r["derivation_id"]]))
    for f in DOC["foods"]:
        got = [(v["nutrient_number"], v["unit"], v["amount"], v["derivation_code"]) for v in f["values"]]
        assert sorted(got, key=str) == sorted(want[f["fdc_id"]], key=str) and len(got) > 60


def test_a_wrong_hash_is_refused(tmp_path):
    with pytest.raises(UsdaSourceError, match="does not match the pinned SHA-256"):
        load_usda_sr_legacy_source(expected_sha256="0" * 64)
    doc = copy.deepcopy(DOC)
    value(doc, 174915, "205")[1]["amount"] = 55.8                                    # one value, one digit
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(UsdaSourceError, match="does not match the pinned SHA-256"):
        load_usda_sr_legacy_source(bad)


def test_the_builder_refuses_any_other_zip_and_writes_nothing(tmp_path):
    other, out = tmp_path / "FoodData_Central_sr_legacy_food_csv_2018-04.zip", tmp_path / "out.json"
    with zipfile.ZipFile(other, "w") as z:
        z.writestr("food.csv", "fdc_id\n174915\n")
    with pytest.raises(SystemExit, match="SHA-256 differs from the pinned USDA file"):
        script("build_usda_sr_legacy_source").main(["--zip", str(other), "--out", str(out)])
    assert not out.exists()


def test_a_wrong_release_or_label_is_refused_even_with_a_matching_hash(tmp_path):
    assert len(load_changed(tmp_path, lambda d: None)) == 13                         # the helper itself is sound
    for change in (lambda d: d.update(release="2019-04"), lambda d: d.update(source_id="usda_fdc_foundation")):
        with pytest.raises(UsdaSourceError, match="not the pinned USDA SR Legacy release"):
            load_changed(tmp_path, change)
    with pytest.raises(UsdaSourceError, match="labelled 'Foundation'"):
        load_changed(tmp_path, lambda d: d["foods"][0].update(data_type="Foundation"))
    with pytest.raises(UsdaSourceError, match="not the pinned USDA Foundation release"):
        load_changed(tmp_path, lambda d: None, load_usda_foundation_source)
    with pytest.raises(UsdaSourceError):
        load_usda_sr_legacy_source(USDA_FOUNDATION_PATH)


def test_a_missing_nutrient_stays_missing_and_never_becomes_zero(tmp_path):
    def drop(doc):
        for number in ("291", "205"):
            food, v = value(doc, 172421, number)
            food["values"].remove(v)
    source = load_changed(tmp_path, drop)
    rec = source[LENTILS]
    assert all((rec.engine_nutrients()[k].state, rec.engine_nutrients()[k].value) == ("not_reported", None)
               for k in ("fiber_g", "carbohydrate_g"))
    (food,) = build_candidate_catalogue(source, [cr.imported_review(rec, "production")], EVID,
                                        catalogue_id="test-missing", version="1.0.0").foods
    assert food.nutrients["fiber_g"].value is None and food.completeness["missing_nutrients"] == ["carbohydrate_g", "fiber_g"]
    assert "required_nutrient_not_reported:carbohydrate_g" in cr.food_review_problems(complete_review(rec), rec)


def test_an_unknown_or_absent_derivation_code_is_never_trusted(tmp_path, sr):
    unknown = load_changed(tmp_path, lambda d: value(d, 174915, "205")[1].update(derivation_code="QQ"))[PITA]
    for rec, key in ((unknown, "carbohydrate_g"), (sr[PITA], "protein_g")):
        assert rec.engine_sources[key].basis == "not_stated"
        flag = f"medium:USDA_DERIVATION_NOT_STATED:{key}"                            # a reviewer must accept it
        assert flag in rec.quality_flags and f"quality_flag_not_accepted:{flag}" in cr.food_review_problems(complete_review(rec), rec)


def test_an_id_in_both_releases_is_refused(foundation, sr, tmp_path):
    assert len(load_usda_candidate_sources()) == len(foundation) + len(sr)
    both = load_changed(tmp_path, lambda d: d["foods"][0].update(fdc_id=748967))     # the id of the Foundation egg
    with pytest.raises(UsdaSourceError, match="in two releases: usda_fdc:748967"):
        combine_sources(foundation, both)
    with pytest.raises(UsdaSourceError, match="duplicate record"):
        load_changed(tmp_path, lambda d: d["foods"].append(d["foods"][0]))
    with pytest.raises(ValueError, match="in two candidate catalogues"):
        combine_catalogues(CAND, SR.model_copy(update={"foods": (*SR.foods, CAND.foods[0])}))


def test_records_are_immutable_and_raw_gives_a_copy(sr):
    with pytest.raises(ValueError):
        sr[PITA].name_en = "another"
    sr[PITA].raw()["values"].clear()
    assert sr[PITA].raw()["values"]


def test_every_record_says_that_sr_legacy_is_not_updated_and_why_it_was_chosen(sr, foundation):
    for rec in sr.values():
        assert NOT_UPDATED_FLAG in rec.quality_flags and "last released in April 2018" in rec.source_decision["update_status"]
        assert rec.source_decision["source"] == "usda_fdc_sr_legacy" and rec.source_decision["record_choice"]
        assert "excluded" in rec.source_decision["bahrain_fct"] and "NOT a verified match" in rec.source_decision["regional_use"]
    assert "ENRICHED" in sr[PITA].source_decision["reviewer_note"]
    assert not any(NOT_UPDATED_FLAG in r.quality_flags for r in foundation.values())


# =========================================================================================== the candidate foods
def test_the_new_foods_are_unreviewed_drafts_and_no_allergen_counts_as_absent(sr, foundation):
    source = {**sr, **{ref: foundation[ref] for ref in (FETA, ORANGE)}}
    assert [r.food_ref for r in DRAFTS] == sorted(sr) and {r.food_ref for r in ADDITION_DRAFTS} == {FETA, ORANGE}
    for r in DRAFTS + ADDITION_DRAFTS:
        assert r == cr.imported_review(source[r.food_ref], "production")             # nothing at all is decided
    for f in ADDED:
        assert (f.approval_status, f.review_status, f.production_usable) == ("not_approved", "imported", False)
        assert {a.status for a in f.allergens.values()} <= {"unknown", "present"} and f.name_ar is None
    form = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
    assert form["dietary_attributes"] == {} and set(NEW) <= set(form["arabic_names"])     # a name only; no diet is stated


def test_feta_and_orange_are_the_foundation_records_and_the_fibre_of_feta_stays_missing(foundation):
    feta, orange = (next(f for f in ADDITIONS.foods if f.canonical_id == ref) for ref in (FETA, ORANGE))
    shown = lambda f: {k: (n.value, n.source_nutrient, n.derivation_code) for k, n in f.nutrients.items()}        # noqa: E731
    assert (feta.name_en, feta.source_release) == ("Cheese, feta, whole milk, crumbled", None)
    assert shown(feta) == {"energy_kcal": (273.472498, "958", "NC"), "carbohydrate_g": (5.58318, "205", "NC"),
                           "protein_g": (19.70782, "203", "NC"), "fat_g": (19.08, "204", "A"), "fiber_g": (None, None, None)}
    assert feta.nutrients["fiber_g"].state == "not_reported" and feta.completeness["missing_nutrients"] == ["fiber_g"]
    assert feta.nutrients["energy_kcal"].needs_acceptance                            # USDA publishes no nutrient 208 here
    assert (orange.name_en, orange.source_release) == ("Oranges, raw, navels", None)
    assert shown(orange) == {"energy_kcal": (47, "208", "NC"), "carbohydrate_g": (11.8, "205", "NC"), "protein_g": (0.91, "203", "NC"),
                             "fat_g": (0.15, "204", "A"), "fiber_g": (2, "291", "A")}
    assert all(f.source_record_sha256 == foundation[f.canonical_id].record_sha256 for f in ADDITIONS.foods)


def test_the_few_samples_behind_the_dates_are_recorded(sr):
    dates = sr["usda_fdc:168191"]
    assert {v.data_points for v in dates.values if v.nutrient_number in ("203", "204", "291")} == {2}
    assert "2 data points" in dates.source_decision["reviewer_note"]


def test_the_candidate_file_is_current_and_valid_together_with_the_foundation_foods(sr, foundation):
    built = build_candidate_catalogue(sr, DRAFTS, ADDED_EVID, catalogue_id=SR.catalogue_id, version=SR.version)
    assert built == SR
    assert ADDITIONS == build_candidate_catalogue(foundation, ADDITION_DRAFTS, ADDED_EVID, catalogue_id=ADDITIONS.catalogue_id, version="1.0.0")
    assert (len(ALL.foods), len(CAND.foods), len(SR.foods), len(ADDITIONS.foods)) == (54, 39, 13, 2)
    reviews = reviews_of("food_reviews_draft") + ADDITION_DRAFTS
    source = combine_sources(foundation, sr)
    assert validate_candidate_catalogue(ALL, source, reviews + DRAFTS, ALL_EVID) == []
    relabelled = ALL.model_copy(update={"foods": tuple(f.model_copy(update={"source_release": None}) for f in ALL.foods)})
    assert len([p for p in validate_candidate_catalogue(relabelled, source, reviews + DRAFTS, ALL_EVID)
                if "names another release" in p]) == 13


def test_the_earlier_foods_meals_and_evidence_keep_their_hashes():
    assert CAND.sha256 == "443e981f58a5541f2d83065ae3cc8087a05340a082dced0ff5d527b35e83c9e3"
    assert EVID.sha256 == "a13c1ce9c0e65b7d801887a10039644352282e1f70df80972f91adb9da7ba2af"
    assert (len(CAND.foods), len(DEFS)) == (39, 19) and not any("source_release" in f.model_dump() for f in CAND.foods)
    assert not {c.food_ref for d in DEFS for c in d.components} & set(NEW)                            # the local meals have a file of their own


def test_the_review_worksheet_names_the_right_release_for_every_food():
    ws = script("food_meal_worksheet")
    foods = next(s for s in ws.sheets() if s.name == "Foods")
    at = foods.columns.index("Food source")
    shown = {r[0]: r[at] for r in foods.rows}
    assert set(shown) == {f.canonical_id for f in ALL.foods}
    for f in (*CAND.foods, *ADDITIONS.foods):
        assert "Foundation 2026-10-29" in shown[f.canonical_id] and "SR Legacy" not in shown[f.canonical_id]
    for f in SR.foods:
        assert "SR Legacy 2018-04 (last released in April 2018, not updated)" in shown[f.canonical_id]
        assert "Foundation" not in shown[f.canonical_id]


# ==================================================================================================== the release
def test_only_the_first_39_foods_follow_the_release_settings_without_a_review():
    assert FIRST_FOODS == {f.canonical_id for f in CAND.foods} and not FIRST_FOODS & set(NEW)


@pytest.mark.parametrize("ref", OFFERED)
def test_no_added_food_is_released_without_its_own_approved_review(ref):
    """Feta and orange come from Foundation like the first 39; they must not pass because of that."""
    rest = with_synthetic_approval(*(x for x in NEW if x != ref))                    # every OTHER added food is approved
    rel = build_release(settings(), rest, EVID, DEFS, PROP)
    assert ref not in rel.catalogue.foods and len(rel.catalogue.foods) == 52
    assert dict(rel.manifest["excluded_foods"]) == {ref: "food_review_not_approved", FAVA: WITHDRAWN}
    assert ref in build_release(settings(), with_synthetic_approval(ref), EVID, DEFS, PROP).catalogue.foods


def test_a_foundation_food_that_somebody_adds_later_needs_a_review_too(foundation):
    roma = foundation["usda_fdc:1999634"]                                            # not a GMP food today
    extra = build_candidate_catalogue(foundation, [cr.imported_review(roma, "production")], EVID, catalogue_id="test-later", version="1.0.0")
    rel = build_release(settings(), combine_catalogues(CAND, extra), EVID, DEFS, PROP)
    assert roma.food_ref not in rel.catalogue.foods and len(rel.catalogue.foods) == 39


@pytest.mark.parametrize("ref", [PITA, FETA, ORANGE])
def test_an_unreviewed_added_food_changes_no_release_and_serves_in_no_meal_or_rule(ref):
    before, after = (build_release(settings(), c, EVID, DEFS, PROP) for c in (CAND, ALL))
    assert after.catalogue.sha256 == before.catalogue.sha256 and after.registry.sha256 == before.registry.sha256
    assert after.manifest["excluded_foods"] == [(x, WITHDRAWN if x == FAVA else "food_review_not_approved") for x in NEW]
    assert list(after.manifest["food_releases"]) == ["Foundation 2026-10-29"]
    meal = DEFS[0].model_copy(update={"components": (DEFS[0].components[0].model_copy(update={"food_ref": ref}),)})
    rel = build_release(settings(), ALL, EVID, [meal, *DEFS[1:]], PROP)
    assert (meal.template_id, f"food_not_in_release:{ref}") in rel.excluded
    with pytest.raises(ReleaseRefused, match=f"{ref} is not a catalogue food"):
        build_release(settings(substitutions=({**RULE, "to_food_ref": ref},)), ALL, EVID, DEFS, PROP, reviewers=REVIEWERS)


def test_an_unreviewed_added_food_is_never_published(sr, foundation):
    source = {**sr, **{ref: foundation[ref] for ref in (FETA, ORANGE)}}
    result = publish(source, DRAFTS + ADDITION_DRAFTS, [], catalogue_id="test-sr", registry_id="test-sr-registry", version="1.0.0", data_use="production")
    assert result.catalogue is None and {x.item for x in result.exclusions} == set(NEW)


def with_synthetic_approval(*refs):
    """The candidate catalogue as if the review of these foods were approved. SYNTHETIC: nobody approved anything."""
    return ALL.model_copy(update={"foods": tuple(
        f.model_copy(update={"approval_status": "approved"}) if f.canonical_id in refs else f for f in ALL.foods)})


def test_a_release_names_the_right_source_and_release_for_every_food():
    rel = build_release(settings(), with_synthetic_approval(PITA), EVID, DEFS, PROP)
    assert len(rel.catalogue.foods) == 40
    for ref, food in rel.catalogue.foods.items():
        legacy = ref == PITA
        assert food.source_sha256 == (USDA_SR_LEGACY if legacy else USDA_FOUNDATION).sha256
        assert ("SR Legacy 2018-04" in food.source_version) == legacy == (NOT_UPDATED_FLAG in food.quality_flags)
    by_hash = {s.sha256: s for s in rel.catalogue.sources}
    assert set(by_hash) == {USDA_FOUNDATION.sha256, USDA_SR_LEGACY.sha256}
    assert "SR Legacy 2018-04" in by_hash[USDA_SR_LEGACY.sha256].version and "Foundation" in by_hash[USDA_FOUNDATION.sha256].version
    assert "not updated" in by_hash[USDA_SR_LEGACY.sha256].description
    assert {k: v["foods"] for k, v in rel.manifest["food_releases"].items()} == {"Foundation 2026-10-29": 39, "SR Legacy 2018-04": 1}
    assert set(rel.catalogue.foods[PITA].allergen_status.values()) == {"unknown"}    # an approval is no allergen data


def test_a_published_catalogue_names_both_releases_and_the_checker_finds_a_wrong_one(sr, foundation):
    egg = "usda_fdc:748967"
    source = {egg: foundation[egg], PITA: sr[PITA]}
    reviews = [approve(complete_review(r, flags=tuple(f for f in r.quality_flags if f.startswith("medium"))), r) for r in source.values()]
    made = publish(source, reviews, [], catalogue_id="test-two", registry_id="test-two-registry", version="1.0.0", data_use="synthetic_test")
    assert {s.version for s in made.catalogue.sources} == {"FoodData Central Foundation 2026-10-29", "FoodData Central SR Legacy 2018-04"}
    assert check_published(made.catalogue, made.registry, source, reviews, []) == []
    foods = dict(made.catalogue.foods)
    foods[PITA] = foods[PITA].model_copy(update={"source_sha256": USDA_FOUNDATION.sha256})
    wrong = made.catalogue.model_copy(update={"foods": foods})
    assert [p for p in check_published(wrong, made.registry, source, reviews, []) if "another source release than SR Legacy 2018-04" in p]


# ============================================================================================= patients with an allergy
OATS = "usda_fdc:2346396"


def plan_for(monkeypatch, allergen, evidence=EVID, ref=PITA):
    """Seven days for a synthetic patient when the ONLY breakfast is oats with 30 g of the added food (synthetic approval).
    EVID is the evidence of the first 39 foods only: the allergens of the added food are unknown."""
    first = next(d for d in DEFS if d.meal_types == ("breakfast",))
    part = first.components[0]
    parts = tuple(part.model_copy(update={"component_id": f"x{n}", "food_ref": food, "quantity": q, "scalable": True})
                  for n, (food, q) in enumerate(((OATS, 70.0), (ref, 30.0)), 1))
    meals = [first.model_copy(update={"components": parts}), *(d for d in DEFS if "breakfast" not in d.meal_types)]
    rel = build_release(settings(policy={**SYNTHETIC_POLICY, "variety.max_uses_in_window": 7}), with_synthetic_approval(ref), evidence,
                        meals, PROP)
    for made, pins in ((rel.catalogue, catmod.PRODUCTION_CATALOGUES), (rel.registry, tplmod.PRODUCTION_TEMPLATE_REGISTRIES),
                       (rel.policy, polmod.PRODUCTION_POLICIES)):
        name = getattr(made, "catalogue_id", None) or getattr(made, "registry_id", None) or made.policy_id
        monkeypatch.setitem(pins, name, (made.version, made.sha256))
    patient = "synthetic-prod-patient"
    given = {"allergies": AllergyField(status="provided", allergens=(allergen,))} if allergen else {}
    request = fx.request(7, patient=patient, data_use="production")
    bundle = fx.bundle(patient=patient, target_set=_production_targets(patient), **given)
    return generate_meal_plan(request=request, snapshot=make_snapshot(bundle, request_id=request.request_id, created_at=fx.NOW),
                              catalogue=rel.catalogue, registry=rel.registry, policy=rel.policy, now=fx.NOW)


def foods_of(plan):
    return {i.food_ref for d in plan.days for s in d.slots for i in s.meal.items}


@pytest.mark.parametrize("ref", OFFERED)
def test_a_patient_without_an_allergy_can_receive_the_food(monkeypatch, ref):
    plan = plan_for(monkeypatch, None, ref=ref)            # without this the next tests would prove nothing
    assert isinstance(plan, MealPlan) and ref in foods_of(plan)


@pytest.mark.parametrize("ref", OFFERED)
def test_a_patient_with_any_allergy_never_receives_a_food_with_unknown_allergens(monkeypatch, ref):
    for allergen in ALLERGEN_CODES:
        plan = plan_for(monkeypatch, allergen, ref=ref)
        assert not isinstance(plan, MealPlan) and plan.reasons, allergen             # the only breakfast is excluded


@pytest.mark.parametrize("ref", OFFERED)
def test_the_food_filter_names_the_unknown_allergen_as_the_reason(ref):
    """The filter that the generator and the meal replacement share."""
    rel = build_release(settings(), with_synthetic_approval(*NEW), EVID, DEFS, PROP)
    for allergen in (None, *ALLERGEN_CODES):
        given = {"allergies": AllergyField(status="provided", allergens=(allergen,))} if allergen else {}
        reason = FoodFilter(rel.catalogue, fx.bundle(**given), rel.policy, ("energy_kcal", "carbohydrate_g"), "production").reason(ref)
        assert (reason is None) == (allergen is None) and (allergen is None or "allergen" in reason), (allergen, reason)


@pytest.mark.parametrize("ref", [PITA, FETA, ORANGE])
def test_it_is_the_unknown_status_that_keeps_the_food_away(monkeypatch, ref):
    """The same patient and meals, and one made-up statement that the food has no peanut: now there is a plan."""
    absent = next(e for e in EVID.evidence if e.allergen == "peanuts" and e.status == "absent")
    made_up = absent.model_copy(update={"evidence_id": "AE-SYNTHETIC-1", "food_ref": ref, "reference": "SYNTHETIC test statement"})
    plan = plan_for(monkeypatch, "peanuts", EVID.model_copy(update={"evidence": (*EVID.evidence, made_up)}), ref)
    assert isinstance(plan, MealPlan) and ref in foods_of(plan)


def test_all_engine_values_of_the_sr_legacy_foods_are_reported():
    assert all(f.nutrients[k].state == "reported" for f in SR.foods for k in NUTRIENT_KEYS)
