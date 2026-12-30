"""The Arabic names of the foods and meals (decision D5-2), as they are in the project's release settings.
A release is built here only with the SYNTHETIC settings of test_release.py; the project itself has none."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from dms_ml.meal_plan.release import _ARABIC, ReleaseRefused, build_release
from dms_ml.meal_plan.text_screen import engine_text_problem
from test_release import CAND, DEFS, EVID, PROP, settings

ROOT = Path(__file__).resolve().parents[1]
FORM = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
SUPPLIED = json.loads((Path(__file__).parent / "arabic_names_supplied.json").read_text(encoding="utf-8"))
NAMES = FORM["arabic_names"]
PARTS = ("arabic_names", "sources", "arabic_name_sources")
FOODS = {f.canonical_id: f.name_en for f in CAND.foods}
MEALS = {d.template_id: d for d in DEFS}


def differences(names):
    """What is wrong with these names, compared with the list the project lead supplied (id, English name, Arabic name)."""
    template = {d.recipe_id: d.template_id for d in DEFS}
    wanted = {x["id"]: x["name_ar"] for x in SUPPLIED["foods"]} | \
        {template[x["recipe_id"]]: x["name_ar"] for x in SUPPLIED["meals"]}
    return {k: (wanted.get(k), names.get(k)) for k in wanted.keys() | names.keys() if wanted.get(k) != names.get(k)}


def test_every_food_and_every_meal_has_the_supplied_name_and_nothing_else_is_named():
    assert (len(FOODS), len(MEALS), len(NAMES)) == (39, 19, 58)
    assert set(NAMES) == set(FOODS) | set(MEALS)
    assert differences(NAMES) == {} and len(set(NAMES.values())) == 58


def test_the_supplied_list_describes_the_foods_and_meals_gmp_has():
    """The id and the English name were supplied together: a name cannot belong to another food or meal."""
    assert {x["id"]: x["name_en"] for x in SUPPLIED["foods"]} == FOODS
    assert {x["recipe_id"]: x["name_en"] for x in SUPPLIED["meals"]} == {d.recipe_id: d.name_en for d in DEFS}


@pytest.mark.parametrize("key", sorted(NAMES))
def test_a_missing_name_is_noticed(key):
    assert set(differences({k: v for k, v in NAMES.items() if k != key})) == {key}


def test_any_two_swapped_names_are_noticed():
    keys = sorted(NAMES)
    for n, a in enumerate(keys):
        for b in keys[n + 1:]:
            assert set(differences({**NAMES, a: NAMES[b], b: NAMES[a]})) == {a, b}


def test_every_name_passes_the_text_screen_of_the_release():
    for key, name in NAMES.items():
        assert _ARABIC.search(name) and name == name.strip() and len(name) <= 120, key
        assert not engine_text_problem(name), key


def test_every_name_states_the_same_source_which_names_a_role_and_the_drafting():
    (source_id, source), = FORM["sources"].items()
    assert FORM["arabic_name_sources"] == dict.fromkeys(NAMES, source_id)
    assert "Project lead" in source["supplied_by"] and "AI assistant" in source["supplied_by"]


def test_a_synthetic_release_carries_all_names_and_keeps_every_english_name_and_value():
    plain = build_release(settings(), CAND, EVID, DEFS, PROP)
    named = build_release(settings(**{k: FORM[k] for k in PARTS}), CAND, EVID, DEFS, PROP)
    assert named.manifest["without_arabic_name"] == {"foods": 0, "templates": 0} and not named.excluded
    for ref, food in named.catalogue.foods.items():
        assert (food.name_en, food.name_ar) == (FOODS[ref], NAMES[ref])
        assert food.model_copy(update={"name_ar": None}) == plain.catalogue.foods[ref]
    for meal in named.registry.templates:
        assert (meal.name_en, meal.name_ar) == (MEALS[meal.template_id].name_en, NAMES[meal.template_id])
        assert meal.model_copy(update={"name_ar": None}) == plain.registry.template(meal.template_id)


def test_the_names_release_nothing():
    """Everything a person still has to decide is blank, so the settings with these names are refused as before."""
    blank = {k for k, v in FORM.items() if v is None}
    assert blank == {"released_by", "released_at", "alternative_energy", "allergen_absence_basis", "include_draft_template_amounts"}
    assert FORM["dietary_attributes"] == {} and FORM["dietary_attribute_sources"] == {} and FORM["substitutions"] == []
    with pytest.raises(ReleaseRefused, match="allergen_absence_basis.*policy settings without a value"):
        build_release(settings(**{k: v for k, v in FORM.items() if k in (*PARTS, "policy")}, alternative_energy=None,
                               allergen_absence_basis=None, include_draft_template_amounts=None), CAND, EVID, DEFS, PROP)
