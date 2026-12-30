"""Target calculation from patient data by a target protocol (dms_ml/meal_plan/target_protocol.py).

The protocol values below are SYNTHETIC TEST VALUES chosen only to exercise the arithmetic; they are not a
recommendation and not the project's protocol (that document has not been supplied yet)."""
from __future__ import annotations

from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

import meal_plan_fixtures as fx
from dms_ml.meal_plan import policy as polmod
from dms_ml.meal_plan import targets as tgt
from dms_ml.meal_plan.contracts import DateOfBirthField, MealPlan, MeasurementField, SexField, make_snapshot
from dms_ml.meal_plan.generator import generate_meal_plan

from dms_ml.meal_plan.target_protocol import (TargetCalculationRefused, TargetProtocol, age_on, bmi,
                                              calculate_targets, resting_energy, with_calculated_targets)

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)


def protocol(**over):
    base = dict(protocol_id="test-protocol", version="1.0.0", released_by="test-release", released_at=NOW,
                source="SYNTHETIC TEST VALUES (arithmetic test only)", bmr_equation="mifflin_st_jeor_1990",
                activity_factor=1.2, bmi_bands=(), carbohydrate_percent_of_energy=45.0,
                slot_distribution={"breakfast": 0.25, "lunch": 0.35, "dinner": 0.3, "snack_1": 0.1},
                tolerance_percent=10.0, min_age_years=18, max_age_years=100)
    base.update(over)
    return TargetProtocol(**base)


def person(sex="male", height=175.0, weight=80.0, born=date(1980, 1, 10), target_set=None, **more):
    return fx.bundle(target_set=target_set,
                     sex=SexField(status="provided", value=sex, source="test"),
                     height=MeasurementField(status="provided", value=height, unit="cm", measured_on=date(2026, 12, 1),
                                             source="test"),
                     weight=MeasurementField(status="provided", value=weight, unit="kg", measured_on=date(2026, 12, 1),
                                             source="test"),
                     date_of_birth=DateOfBirthField(status="provided", value=born, source="test"), **more)


def test_published_equations_and_bmi_are_computed_exactly():
    # Mifflin-St Jeor: 10*80 + 6.25*175 - 5*46 + 5 = 1668.75 ; women: ... - 161
    assert resting_energy("mifflin_st_jeor_1990", "male", 80, 175, 46) == pytest.approx(1668.75)
    assert resting_energy("mifflin_st_jeor_1990", "female", 80, 175, 46) == pytest.approx(1502.75)
    # Harris-Benedict (Roza & Shizgal): 88.362 + 13.397*80 + 4.799*175 - 5.677*46
    assert resting_energy("harris_benedict_roza_shizgal_1984", "male", 80, 175, 46) == pytest.approx(
        88.362 + 1071.76 + 839.825 - 261.142)
    assert bmi(80, 175) == pytest.approx(26.122, abs=1e-3)
    assert age_on(date(1980, 1, 10), date(2027, 1, 9)) == 46 and age_on(date(1980, 1, 10), date(2027, 1, 10)) == 47


def test_a_target_set_is_calculated_with_per_meal_ranges_and_named_provenance():
    req = fx.request(7)
    ts = calculate_targets(person(), req, protocol(), NOW)
    assert not isinstance(ts, TargetCalculationRefused)
    age = age_on(date(1980, 1, 10), req.start_date)
    energy = resting_energy("mifflin_st_jeor_1990", "male", 80, 175, age) * 1.2
    assert ts.daily["energy_kcal"].minimum == pytest.approx(round(energy * 0.9, 1))
    assert ts.daily["energy_kcal"].maximum == pytest.approx(round(energy * 1.1, 1))
    carb = energy * 0.45 / 4
    assert ts.daily["carbohydrate_g"].maximum == pytest.approx(round(carb * 1.1, 1))
    assert ts.per_slot["lunch"]["energy_kcal"].maximum == pytest.approx(round(energy * 0.35 * 1.1, 1))
    assert set(ts.per_slot) == {s.slot_id for s in req.slot_configuration.slots}
    assert ts.effective_from == req.start_date and ts.effective_until == req.end_date
    assert "mifflin_st_jeor_1990" in ts.provenance.source and "BMI 26.1" in ts.provenance.source


def test_bmi_bands_and_carbohydrate_in_grams():
    band = {"bmi_from": 25, "bmi_to": 30, "energy_factor": 0.9, "note": "SYNTHETIC test band"}
    a = calculate_targets(person(), fx.request(7), protocol(), NOW)
    b = calculate_targets(person(), fx.request(7), protocol(bmi_bands=(band,)), NOW)
    assert b.daily["energy_kcal"].maximum == pytest.approx(round(a.daily["energy_kcal"].maximum / 1.1 * 0.9 * 1.1, 1),
                                                           abs=0.2)
    c = calculate_targets(person(), fx.request(7), protocol(carbohydrate_percent_of_energy=None,
                                                            carbohydrate_grams_per_day=150), NOW)
    assert c.daily["carbohydrate_g"].minimum == 135.0 and c.daily["carbohydrate_g"].maximum == 165.0


@pytest.mark.parametrize("bundle_kw, code", [
    ({"sex": SexField(status="not_collected")}, "patient_data_missing"),
    ({"height": MeasurementField(status="unknown", unit="cm")}, "patient_data_missing"),
    ({"born": date(2015, 1, 1)}, "age_outside_protocol"),
])
def test_missing_patient_data_or_age_outside_the_protocol_is_refused(bundle_kw, code):
    kw = dict(bundle_kw)
    born = kw.pop("born", date(1980, 1, 10))
    b = person(born=born)
    if kw:
        b = b.model_copy(update=kw)
    r = calculate_targets(b, fx.request(7), protocol(), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == code


def test_slot_fractions_must_cover_the_requested_slots_and_sum_to_one():
    r = calculate_targets(person(), fx.request(7), protocol(slot_distribution={"breakfast": 0.5, "lunch": 0.5}), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == "slot_distribution_missing"
    r = calculate_targets(person(), fx.request(7), protocol(slot_distribution={"breakfast": 0.3, "lunch": 0.3,
                                                                               "dinner": 0.3, "snack_1": 0.3}), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == "slot_distribution_invalid"


def test_a_protocol_has_no_defaults_and_rejects_impossible_values():
    with pytest.raises(ValidationError):
        TargetProtocol(protocol_id="p", version="1.0.0")                           # nothing is filled in
    with pytest.raises(ValidationError):
        protocol(bmr_equation="my_own_equation")                                    # only the published ones
    with pytest.raises(ValidationError):
        protocol(carbohydrate_grams_per_day=150)                                    # both carbohydrate modes
    with pytest.raises(ValidationError):
        protocol(bmi_bands=({"bmi_from": 25, "bmi_to": 30, "energy_factor": 0.9, "note": "a"},
                            {"bmi_from": 28, "bmi_to": 35, "energy_factor": 0.8, "note": "b"}))   # overlap


def test_entered_targets_win_and_a_calculation_refusal_changes_nothing():
    req = fx.request(7)
    entered = fx.bundle()                                                          # has synthetic entered targets
    b, why = with_calculated_targets(entered, req, protocol(), NOW)
    assert b is entered and why is None
    no_targets = person()
    b, why = with_calculated_targets(no_targets.model_copy(update={"sex": SexField(status="not_collected")}), req,
                                     protocol(), NOW)
    assert why.code == "patient_data_missing" and b.nutrition_targets.status != "provided"


def test_production_accepts_calculated_targets_only_from_a_released_protocol(monkeypatch):
    req = fx.request(7, data_use="production")
    ts = calculate_targets(person(), req, protocol(protocol_id="gmp-targets", released_by="gmp-release"), NOW)
    assert ts.provenance.approval_status == "released" and ts.provenance.method_id == "gmp-targets"
    b = person(target_set=ts)
    _, reasons = tgt.check_targets(b.model_copy(update={"patient_id": b.patient_id}), req)
    assert any(r.code == "targets_not_approved" for r in reasons)                  # protocol not released
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, ("gmp-targets", "1.0.0"), "0" * 64)
    _, reasons = tgt.check_targets(b, req)
    assert any(r.code == "targets_not_approved" for r in reasons)                  # same version, other content
    released = protocol(protocol_id="gmp-targets", released_by="gmp-release")
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, ("gmp-targets", "1.0.0"), released.sha256)
    assert ts.provenance.source_reference == f"sha256:{released.sha256}"
    _, reasons = tgt.check_targets(b, req)
    assert not any(r.code == "targets_not_approved" for r in reasons)


def test_a_plan_generated_from_calculated_targets_stays_within_them():
    req = fx.request(7)
    # a profile whose calculated needs lie where the SYNTHETIC test meals can reach (about 1,450 kcal / day)
    b, why = with_calculated_targets(person(sex="female", weight=60.0, height=160.0), req,
                                     protocol(tolerance_percent=25.0), NOW)
    assert why is None
    ts = b.nutrition_targets.target_set
    snap = make_snapshot(b, request_id=req.request_id, created_at=fx.NOW)
    plan = generate_meal_plan(request=req, snapshot=snap, catalogue=fx.catalogue(), registry=fx.registry(),
                              policy=fx.policy(variety=polmod.VarietyRules(window_days=7, max_uses_in_window=7)),
                              now=fx.NOW)           # few SYNTHETIC snacks: a looser SYNTHETIC variety rule
    assert isinstance(plan, MealPlan), getattr(plan, "reasons", None)
    assert plan.validation.passed
    for d in plan.days:
        e = d.totals["energy_kcal"]
        assert ts.daily["energy_kcal"].minimum <= e.lower and e.upper <= ts.daily["energy_kcal"].maximum


def test_the_calculation_is_deterministic_so_a_replacement_re_derives_the_same_targets():
    from dms_ml.meal_plan.target_protocol import calculate_for_plan
    a = calculate_for_plan(person(), protocol(), start_date=date(2027, 1, 4), end_date=date(2027, 1, 10),
                           data_use="synthetic_test")
    b = calculate_for_plan(person(), protocol(), start_date=date(2027, 1, 4), end_date=date(2027, 1, 10),
                           data_use="synthetic_test")
    assert a == b and a.target_set_id == "calc-test-protocol-1-0-0"
    assert set(a.per_slot) == {"breakfast", "lunch", "dinner", "snack_1"}          # the protocol's slots
    c = calculate_for_plan(person(weight=81.0), protocol(), start_date=date(2027, 1, 4), end_date=date(2027, 1, 10),
                           data_use="synthetic_test")
    assert c != a                                                                   # new data -> new targets


# ------------------------------------------------------------------------------- protein and fat (SYNTHETIC values)
def rule(limit="range", applies_to="day", **amount):
    return {**amount, "limit": limit, "applies_to": applies_to}


def test_protein_and_fat_are_calculated_from_energy_body_weight_or_fixed_grams():
    req = fx.request(7)
    energy = resting_energy("mifflin_st_jeor_1990", "male", 80, 175, age_on(date(1980, 1, 10), req.start_date)) * 1.2
    ts = calculate_targets(person(), req, protocol(protein=rule(percent_of_energy=20, applies_to="day_and_meals"),
                                                   fat=rule(percent_of_energy=30, limit="maximum")), NOW)
    protein, fat = energy * 0.20 / 4, energy * 0.30 / 9
    assert ts.daily["protein_g"].minimum == round(protein * 0.9, 1) and ts.daily["protein_g"].maximum == round(protein * 1.1, 1)
    assert ts.daily["fat_g"].minimum is None and ts.daily["fat_g"].maximum == round(fat, 1)      # exactly as written
    assert ts.per_slot["lunch"]["protein_g"].maximum == round(protein * 0.35 * 1.1, 1)
    assert all("fat_g" not in r for r in ts.per_slot.values())                     # this rule is for the day only
    ts = calculate_targets(person(), req, protocol(protein=rule(grams_per_kg_body_weight=1.1, limit="minimum"),
                                                   fat=rule(grams_per_day=60)), NOW)
    assert ts.daily["protein_g"].minimum == 88.0 and ts.daily["protein_g"].maximum is None       # 1.1 x 80 kg
    assert (ts.daily["fat_g"].minimum, ts.daily["fat_g"].maximum) == (54.0, 66.0)
    assert ts.targeted_nutrients == ("energy_kcal", "carbohydrate_g", "protein_g", "fat_g")
    assert calculate_targets(person(), req, protocol(), NOW).targeted_nutrients == ("energy_kcal", "carbohydrate_g")


@pytest.mark.parametrize("bad", [
    {}, {"percent_of_energy": 20, "grams_per_day": 80, "limit": "range", "applies_to": "day"},
    {"percent_of_energy": 20, "applies_to": "day"}, {"percent_of_energy": 20, "limit": "range"},
    {"percent_of_energy": 0, "limit": "range", "applies_to": "day"},
    {"percent_of_energy": 20, "limit": "about", "applies_to": "day"}])
def test_an_incomplete_or_ambiguous_protein_rule_is_rejected(bad):
    with pytest.raises(ValidationError):
        protocol(protein=bad)


@pytest.mark.parametrize("protein, fat", [
    (rule(percent_of_energy=40), rule(percent_of_energy=40)),                       # 45 + 40 + 40 % of the energy
    (rule(grams_per_kg_body_weight=5, limit="minimum"), None),                      # 400 g protein
    (rule(percent_of_energy=10), rule(percent_of_energy=10)),                       # 65 % cannot reach the energy
])
def test_amounts_that_cannot_add_up_to_the_energy_are_refused(protein, fat):
    r = calculate_targets(person(), fx.request(7), protocol(protein=protein, fat=fat), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == "macronutrients_contradict_energy"


def _plan_for(cat=None, **rules):
    req = fx.request(7)
    b, why = with_calculated_targets(person(sex="female", weight=60.0, height=160.0), req,
                                     protocol(tolerance_percent=25.0, **rules), NOW)
    assert why is None
    return generate_meal_plan(request=req, snapshot=make_snapshot(b, request_id=req.request_id, created_at=fx.NOW),
                              catalogue=cat or fx.catalogue(), registry=fx.registry(), now=fx.NOW,
                              policy=fx.policy(variety=polmod.VarietyRules(window_days=7, max_uses_in_window=7)))


def test_protein_and_fat_rules_change_the_plan_and_hold_on_every_day():
    def days(plan, nutrient):
        assert isinstance(plan, MealPlan) and plan.validation.passed
        return [d.totals[nutrient].lower for d in plan.days]
    without = _plan_for()
    assert min(days(without, "protein_g")) < 90 and max(days(without, "fat_g")) > 48.3   # the rules below do matter
    assert min(days(_plan_for(protein=rule(grams_per_kg_body_weight=1.5, limit="minimum")), "protein_g")) >= 90
    limited = _plan_for(fat=rule(percent_of_energy=30, limit="maximum"))
    assert max(days(limited, "fat_g")) <= limited.targets_used.daily["fat_g"].maximum < 50
    refused = _plan_for(protein=rule(grams_per_day=180, limit="minimum"))
    assert not isinstance(refused, MealPlan) and refused.reasons                    # never "as close as possible"


def test_a_food_without_a_protein_value_is_not_used_when_protein_is_targeted():
    from dms_ml.meal_plan.contracts import FoodNutrient
    used = {it.food_ref for d in _plan_for().days for s in d.slots for it in s.meal.items}
    planned = 0
    for food_ref in sorted(used):
        food = fx.catalogue().foods[food_ref]
        cat = fx.catalogue(extra=(food.model_copy(update={"nutrients": {
            **food.nutrients, "protein_g": FoodNutrient(state="not_reported")}}),))
        assert isinstance(_plan_for(cat), MealPlan)                                 # not targeted: the food may be used
        plan = _plan_for(cat, protein=rule(grams_per_day=40, limit="minimum"))      # a rule for the day only
        if isinstance(plan, MealPlan):                                              # else refused: too few meals left
            planned += 1
            assert food_ref not in {it.food_ref for d in plan.days for s in d.slots for it in s.meal.items}
    assert planned >= 3                                                             # the check above really ran


# -------------------------------------------------------------------------------- from approved values to a file
def _builder():
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("build_target_protocol", root / "scripts/build_target_protocol.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, root / "data/release/gmp_target_protocol_settings_v1.json"


SETTINGS = {"protocol_id": "synthetic-protocol", "version": "1.0.0", "released_by": "test-release",
            "released_at": "2026-12-28T09:00:00Z", "source": "SYNTHETIC TEST VALUES", "bmr_equation": "mifflin_st_jeor_1990",
            "activity_factor": 1.2, "bmi_bands": [], "carbohydrate": {"percent_of_energy": 45.0},
            "protein": rule(percent_of_energy=20), "fat": "not_targeted", "tolerance_percent": 10.0,
            "slot_distribution": {"breakfast": 0.3, "lunch": 0.4, "dinner": 0.3}, "min_age_years": 18, "max_age_years": 100}


def test_the_projects_settings_file_contains_no_value_and_is_refused(tmp_path, capsys):
    import json
    mod, blank = _builder()
    settings = json.loads(blank.read_text(encoding="utf-8"))
    decided = {k for k in mod.DECIDED if settings[k] is not None}
    assert set(settings) - {"_readme", "_help"} == set(mod.DECIDED) and decided == {"protocol_id", "version"}
    assert mod.main([str(blank), str(tmp_path / "out.json")]) == 1 and not (tmp_path / "out.json").exists()
    assert len(json.loads(capsys.readouterr().out)["refused"]) == len(mod.DECIDED) - 2


@pytest.mark.parametrize("change, message", [
    ({"fat": None}, "fat is not decided"), ({"protien": 1}, "protien is not a known setting"),
    ({"carbohydrate": {"percent_of_energy": 45, "grams_per_day": 150}}, "carbohydrate needs exactly one"),
    ({"carbohydrate": {"percent_of_energy": None}}, "carbohydrate.percent_of_energy is not decided"),
    ({"slot_distribution": {"breakfast": 0.3, "lunch": 0.3}}, "slot_distribution adds up to 0.6"),
    ({"protein": {"percent_of_energy": 20}}, "protein.limit"), ({"activity_factor": 9}, "activity_factor")])
def test_a_missing_or_wrong_setting_is_named_and_refused(change, message):
    protocol_, problems = _builder()[0].protocol_from({**SETTINGS, **change})
    assert protocol_ is None and any(message in p for p in problems), problems


def test_approved_settings_become_a_file_that_is_used_only_after_its_registration(tmp_path, capsys, monkeypatch):
    import json
    from dms_ml.meal_plan.target_protocol import is_released_protocol
    mod, _ = _builder()
    src, out = tmp_path / "settings.json", tmp_path / "protocol.json"
    src.write_text(json.dumps(SETTINGS), encoding="utf-8")
    assert mod.main([str(src), str(out)]) == 0
    printed = json.loads(capsys.readouterr().out)
    built = TargetProtocol.model_validate_json(out.read_text(encoding="utf-8"))
    assert built.sha256 == printed["backend_environment"]["DMS_GMP_TARGET_PROTOCOL_SHA256"]
    assert built.protein.percent_of_energy == 20 and built.fat is None and printed["not_targeted"] == ["fat"]
    assert not is_released_protocol(built)
    key, sha = printed["registry_line"]["targets.RELEASED_TARGET_PROTOCOLS"]
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, tuple(key), sha)
    assert is_released_protocol(built)
    assert mod.main([str(src), str(out)]) == 1                                      # never overwritten
    src.write_text('{"version": "1.0.0", "version": "2.0.0"}', encoding="utf-8")
    assert mod.main([str(src), str(tmp_path / "other.json")]) == 1


# --------------------------------------------------- settings that were accepted and failed later, for every patient
@pytest.mark.parametrize("change, message", [
    ({"released_at": "2026-12-28T09:00:00"}, "released_at"), ({"released_at": "2026-12-28"}, "released_at"),
    ({"released_at": 5}, "released_at"), ({"released_at": "2099-01-01T00:00:00Z"}, "released_at is in the future"),
    ({"slot_distribution": {"brunch": 0.5, "dinner": 0.5}}, "slot_distribution.brunch"),
    ({"slot_distribution": {"dinner": True}}, "slot_distribution.dinner"),
    ({"protocol_id": "test-protocol"}, "reserved for tests"), ({"protocol_id": "g" * 41}, "protocol_id"),
    ({"activity_factor": True}, "activity_factor"), ({"activity_factor": "1.2"}, "activity_factor"),
    ({"carbohydrate": {"percent_of_energy": "45"}}, "carbohydrate_percent_of_energy"),
    ({"min_age_years": True}, "min_age_years")])
def test_a_setting_that_could_not_work_later_is_refused_by_the_tool(change, message):
    built, problems = _builder()[0].protocol_from({**SETTINGS, **change})
    assert built is None and any(message in p for p in problems), problems


@pytest.mark.parametrize("over", [
    {"protein": rule(grams_per_day=0.1, applies_to="day_and_meals")},
    {"slot_distribution": {"breakfast": 0.00001, "lunch": 0.35, "dinner": 0.54999, "snack_1": 0.1}}])
def test_an_amount_that_rounds_to_zero_is_refused_and_raises_nothing(over):
    r = calculate_targets(person(), fx.request(7), protocol(**over), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == "targets_not_usable"


@pytest.mark.parametrize("name", ["height", "weight"])
def test_a_measurement_from_the_future_is_not_used(name):
    from datetime import timedelta
    p = person()
    day = p.generated_at.date()
    def dated(d):
        return p.model_copy(update={name: getattr(p, name).model_copy(update={"measured_on": d})})
    assert not isinstance(calculate_targets(dated(day + timedelta(days=1)), fx.request(7), protocol(), NOW),
                          TargetCalculationRefused)                                 # the patient's local date
    r = calculate_targets(dated(day + timedelta(days=2)), fx.request(7), protocol(), NOW)
    assert isinstance(r, TargetCalculationRefused) and r.code == "patient_data_invalid" and name in r.detail


def test_a_test_protocol_can_never_be_released(monkeypatch):
    from dms_ml.meal_plan.target_protocol import is_released_protocol
    p = protocol()
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, (p.protocol_id, p.version), p.sha256)
    assert not is_released_protocol(p)


def test_the_independent_validator_checks_the_protocol_content_too(monkeypatch):
    from dms_ml.meal_plan.targets import is_released_method
    p = protocol(protocol_id="gmp-targets", released_by="gmp-release")
    provenance = calculate_targets(person(), fx.request(7, data_use="production"), p, NOW).provenance
    key = ("gmp-targets", "1.0.0")
    assert not is_released_method(provenance)
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, key, p.sha256)
    assert is_released_method(provenance)
    changed = protocol(protocol_id="gmp-targets", released_by="gmp-release", activity_factor=1.3)
    monkeypatch.setitem(tgt.RELEASED_TARGET_PROTOCOLS, key, changed.sha256)
    assert not is_released_method(provenance)
    import inspect
    from dms_ml.meal_plan import validator
    assert "is_released_method(ts.provenance)" in inspect.getsource(validator)


@pytest.mark.parametrize("group, name, value", [
    ("portion", "min_scale", True), ("portion", "max_scale", "1.5"), ("variety", "max_uses_in_window", "3"),
    ("preservation", "accept_estimated_portions", 1), (None, "require_known_medications", "no"),
    (None, "allow_ambiguous_basis", 0)])
def test_a_policy_value_of_the_wrong_kind_is_refused_and_never_converted(group, name, value):
    raw = fx.policy().model_dump(mode="json")
    assert polmod.GenerationPolicy.model_validate(raw) == fx.policy()
    (raw[group] if group else raw)[name] = value
    with pytest.raises(ValidationError):
        polmod.GenerationPolicy.model_validate(raw)


# --------------------------------- every kind of rule and every edge, against arithmetic written out separately here
@pytest.mark.parametrize("scope", ["day", "day_and_meals"])
@pytest.mark.parametrize("limit", ["range", "minimum", "maximum"])
@pytest.mark.parametrize("nutrient, amount", [
    ("protein_g", {"percent_of_energy": 20}), ("protein_g", {"grams_per_day": 95}),
    ("protein_g", {"grams_per_kg_body_weight": 1.2}), ("fat_g", {"percent_of_energy": 30}),
    ("fat_g", {"grams_per_day": 65}), ("fat_g", {"grams_per_kg_body_weight": 0.8})])
def test_every_kind_of_rule_gives_exactly_the_written_amount(nutrient, amount, limit, scope):
    req = fx.request(7)
    age = req.start_date.year - 1980 - ((req.start_date.month, req.start_date.day) < (1, 10))
    energy = (10 * 80 + 6.25 * 175 - 5 * age + 5) * 1.2
    kind, value = next(iter(amount.items()))
    grams = {"percent_of_energy": energy * value / 100 / {"protein_g": 4, "fat_g": 9}[nutrient],
             "grams_per_day": value, "grams_per_kg_body_weight": value * 80}[kind]
    ts = calculate_targets(person(), req, protocol(**{nutrient[:-2]: rule(limit, scope, **amount)}), NOW)
    shares = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.3, "snack_1": 0.1}
    for got, share in [(ts.daily, 1.0)] + [(ts.per_slot[s], x) for s, x in shares.items()]:
        if share != 1.0 and scope == "day":
            assert nutrient not in got
            continue
        low, high = got[nutrient].minimum, got[nutrient].maximum
        factors = {"range": (0.9, 1.1), "minimum": (1, None), "maximum": (None, 1)}[limit]
        for bound, factor in zip((low, high), factors):
            assert bound is None if factor is None else bound == pytest.approx(grams * share * factor, abs=0.051)


@pytest.mark.parametrize("weight, factor", [(99.9, 1.0), (100.0, 0.9), (119.9, 0.9), (120.0, 0.8), (139.9, 0.8), (140.0, 1.0)])
def test_a_bmi_band_includes_its_start_and_excludes_its_end(weight, factor):
    """At 200 cm the BMI is weight / 4: the SYNTHETIC bands 25-30 and 30-35 touch and do not overlap."""
    bands = tuple({"bmi_from": a, "bmi_to": z, "energy_factor": f, "note": "SYNTHETIC test band"}
                  for a, z, f in ((25, 30, 0.9), (30, 35, 0.8)))
    req = fx.request(7)
    plain, banded = (calculate_targets(person(height=200.0, weight=weight), req, protocol(bmi_bands=x), NOW)
                     .daily["energy_kcal"].maximum for x in ((), bands))
    assert banded == pytest.approx(plain * factor, abs=0.11)


def test_the_age_limits_are_inclusive_and_counted_on_the_first_day_of_the_plan():
    start = date(2027, 1, 4)
    def result(born):
        r = calculate_for(person(born=born), protocol(min_age_years=18, max_age_years=40), start)
        return getattr(r, "code", "ok")
    assert result(date(2009, 1, 4)) == "ok"                                        # 18 on that day
    assert result(date(2009, 1, 5)) == "age_outside_protocol"                      # 18 one day later
    assert result(date(1986, 1, 5)) == "ok"                                        # still 40
    assert result(date(1986, 1, 4)) == "age_outside_protocol"                      # 41 on that day


def calculate_for(bundle, proto, start):
    from datetime import timedelta
    from dms_ml.meal_plan.target_protocol import calculate_for_plan
    return calculate_for_plan(bundle, proto, start_date=start, end_date=start + timedelta(days=6), data_use="synthetic_test")


def test_the_other_published_equation_for_women():
    assert resting_energy("harris_benedict_roza_shizgal_1984", "female", 60, 160, 40) == pytest.approx(
        447.593 + 554.82 + 495.68 - 173.2)


@pytest.mark.parametrize("name, allowed, refused", [
    ("activity_factor", (1.0, 2.5), (0.99, 2.51)), ("tolerance_percent", (0.1, 50), (0, 50.1)),
    ("carbohydrate_percent_of_energy", (0.1, 100), (0, 100.1)), ("min_age_years", (0, 100), (-1, 101)),
    ("max_age_years", (18, 120), (17, 121))])
def test_every_limit_of_a_protocol_value(name, allowed, refused):
    for value in allowed:
        assert getattr(protocol(**{name: value}), name) == value
    for value in (*refused, float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            protocol(**{name: value})
