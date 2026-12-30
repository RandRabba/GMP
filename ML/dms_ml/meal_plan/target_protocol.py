"""Nutritional targets CALCULATED from the patient's data by a released target protocol (target path B).

Every number comes from the protocol document; nothing has a default:

    protocol = TargetProtocol.model_validate_json(<released protocol file>)      (pinned by path + SHA-256)
    result = calculate_targets(bundle, request, protocol, now)  -> TargetSet | TargetCalculationRefused

Steps (each one fixed by the protocol, none chosen here):
1. BMI = weight (kg) / height (m)^2 - arithmetic only.
2. Resting energy: one of the published equations below, selected by `bmr_equation`:
   * "mifflin_st_jeor_1990": Mifflin MD, St Jeor ST et al., Am J Clin Nutr 1990;51:241-7
     men 10 W + 6.25 H - 5 A + 5; women 10 W + 6.25 H - 5 A - 161 (W kg, H cm, A years; kcal/day);
   * "harris_benedict_roza_shizgal_1984": Roza AM, Shizgal HM, Am J Clin Nutr 1984;40:168-82
     men 88.362 + 13.397 W + 4.799 H - 5.677 A; women 447.593 + 9.247 W + 3.098 H - 4.330 A.
3. Daily energy = resting energy x `activity_factor` (ONE factor for every patient: activity level is not collected).
4. Optional BMI bands: energy x band factor (the protocol lists the bands; an empty list means "no adjustment").
5. Carbohydrate: `carbohydrate_percent_of_energy` (energy x % / 4 kcal per g) or `carbohydrate_grams_per_day`.
   Protein and fat, each only when the protocol has a rule for it (`MacronutrientRule`): percent of energy (4 and
   9 kcal per g), grams per day, or grams per kg of body weight; as a range, a minimum or a maximum; for the day only,
   or for every meal as well. A nutrient without a rule is not targeted. Amounts that cannot add up to the energy
   target are refused.
6. Per meal slot: `slot_distribution` fractions (they must cover the request's slots and sum to 1).
7. Ranges: target +/- `tolerance_percent` (a protein or fat minimum / maximum is used exactly as written).

Refusals are explicit (missing patient data, age outside the protocol's range, a slot without a fraction, ...);
missing values are never filled in.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import Field, ValidationError, model_validator

from .contracts import (ID, SEMVER, SLOT_ID, TEST_PREFIX, Contract, GenerationRequest, NutrientRange, PatientDataBundle,
                        SettingInt, SettingNumber, TargetProvenance, TargetSet, UtcDatetime, sha256_of)
from .targets import last_measurement_day

EQUATIONS = ("mifflin_st_jeor_1990", "harris_benedict_roza_shizgal_1984")
KCAL_PER_G_CARBOHYDRATE = 4.0          # the general Atwater factor for carbohydrate
KCAL_PER_G = {"carbohydrate_g": KCAL_PER_G_CARBOHYDRATE, "protein_g": 4.0, "fat_g": 9.0}       # general Atwater factors


class BmiBand(Contract):
    bmi_from: SettingNumber = Field(ge=0, le=100)          # inclusive
    bmi_to: SettingNumber = Field(gt=0, le=100)            # exclusive
    energy_factor: SettingNumber = Field(gt=0.3, le=1.5)
    note: str = Field(min_length=3, max_length=200)

    @model_validator(mode="after")
    def _v(self):
        if self.bmi_to <= self.bmi_from:
            raise ValueError("a BMI band ends after it starts")
        return self


class MacronutrientRule(Contract):
    """How the protocol sets protein or fat. Every choice is stated in the protocol; none has a default."""
    percent_of_energy: SettingNumber | None = Field(None, gt=0, le=100)
    grams_per_day: SettingNumber | None = Field(None, gt=0, le=1000)
    grams_per_kg_body_weight: SettingNumber | None = Field(None, gt=0, le=10)
    limit: Literal["range", "minimum", "maximum"]        # range: +/- the protocol's tolerance
    applies_to: Literal["day", "day_and_meals"]          # day_and_meals: also split by slot_distribution

    @model_validator(mode="after")
    def _v(self):
        if sum(v is not None for v in (self.percent_of_energy, self.grams_per_day, self.grams_per_kg_body_weight)) != 1:
            raise ValueError("give exactly one of percent_of_energy / grams_per_day / grams_per_kg_body_weight")
        return self

    def grams(self, nutrient: str, energy_kcal: float, weight_kg: float) -> float:
        if self.percent_of_energy is not None:
            return energy_kcal * self.percent_of_energy / 100.0 / KCAL_PER_G[nutrient]
        return self.grams_per_day if self.grams_per_day is not None else self.grams_per_kg_body_weight * weight_kg

    def range_for(self, grams: float, tolerance_percent: float) -> NutrientRange:
        if self.limit == "range":
            return _range(grams, tolerance_percent)
        return NutrientRange(**{self.limit: round(grams, 1)})


class TargetProtocol(Contract):
    protocol_id: str = Field(pattern=ID, max_length=40)
    version: str = Field(pattern=SEMVER)
    released_by: str = Field(pattern=ID, description="who released this protocol version (project role / id)")
    released_at: UtcDatetime
    source: str = Field(min_length=5, max_length=300, description="where the protocol's values come from")
    bmr_equation: str
    activity_factor: SettingNumber = Field(ge=1.0, le=2.5)
    bmi_bands: tuple[BmiBand, ...]
    carbohydrate_percent_of_energy: SettingNumber | None = Field(None, gt=0, le=100)
    carbohydrate_grams_per_day: SettingNumber | None = Field(None, gt=0, le=1000)
    protein: MacronutrientRule | None = None       # None: the protocol does not target it
    fat: MacronutrientRule | None = None
    slot_distribution: dict[Annotated[str, Field(pattern=SLOT_ID)], SettingNumber]
    tolerance_percent: SettingNumber = Field(gt=0, le=50)
    min_age_years: SettingInt = Field(ge=0, le=120)
    max_age_years: SettingInt = Field(ge=0, le=120)

    @model_validator(mode="after")
    def _v(self):
        if self.bmr_equation not in EQUATIONS:
            raise ValueError(f"bmr_equation must be one of {EQUATIONS}")
        if (self.carbohydrate_percent_of_energy is None) == (self.carbohydrate_grams_per_day is None):
            raise ValueError("give exactly one of carbohydrate_percent_of_energy / carbohydrate_grams_per_day")
        if not self.slot_distribution or any(not (0 < v < 1) and v != 1 for v in self.slot_distribution.values()):
            raise ValueError("every slot fraction is in (0, 1]")
        bands = sorted(self.bmi_bands, key=lambda b: b.bmi_from)
        for a, b in zip(bands, bands[1:]):
            if b.bmi_from < a.bmi_to:
                raise ValueError("BMI bands must not overlap")
        if self.max_age_years < self.min_age_years:
            raise ValueError("max_age_years before min_age_years")
        return self

    @property
    def sha256(self) -> str:
        return sha256_of(self)


def is_released_protocol(protocol: TargetProtocol) -> bool:
    """Listed in targets.RELEASED_TARGET_PROTOCOLS with exactly this content hash (never a "test-" protocol)."""
    from .targets import RELEASED_TARGET_PROTOCOLS
    return not protocol.protocol_id.startswith(TEST_PREFIX) and \
        RELEASED_TARGET_PROTOCOLS.get((protocol.protocol_id, protocol.version)) == protocol.sha256


def protocol_reference(sha256: str) -> str:
    """How a target set names the exact protocol content it was calculated with (kept with every plan)."""
    return f"sha256:{sha256}"


@dataclass(frozen=True)
class TargetCalculationRefused:
    code: str
    detail: str


def bmi(weight_kg: float, height_cm: float) -> float:
    return weight_kg / (height_cm / 100.0) ** 2


def age_on(birth: date, day: date) -> int:
    return day.year - birth.year - ((day.month, day.day) < (birth.month, birth.day))


def resting_energy(equation: str, sex: str, weight_kg: float, height_cm: float, age: int) -> float:
    if equation == "mifflin_st_jeor_1990":
        return 10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if sex == "male" else -161)
    if equation == "harris_benedict_roza_shizgal_1984":
        if sex == "male":
            return 88.362 + 13.397 * weight_kg + 4.799 * height_cm - 5.677 * age
        return 447.593 + 9.247 * weight_kg + 3.098 * height_cm - 4.330 * age
    raise ValueError(f"unknown equation {equation!r}")


def _range(value: float, tolerance_percent: float) -> NutrientRange:
    t = tolerance_percent / 100.0
    return NutrientRange(minimum=round(value * (1 - t), 1), maximum=round(value * (1 + t), 1))


def _energy_contradiction(daily: dict[str, NutrientRange]) -> str | None:
    """Arithmetic only: can carbohydrate, protein and fat within their ranges add up to the energy range at all?"""
    macros = {k: daily[k] for k in KCAL_PER_G if k in daily}
    least = sum(KCAL_PER_G[k] * (r.minimum or 0.0) for k, r in macros.items())
    if least > daily["energy_kcal"].maximum:
        return f"the smallest allowed amounts already give {least:.0f} kcal, above the energy maximum"
    if len(macros) == len(KCAL_PER_G) and all(r.maximum is not None for r in macros.values()):
        most = sum(KCAL_PER_G[k] * r.maximum for k, r in macros.items())
        if most < daily["energy_kcal"].minimum:
            return f"the largest allowed amounts give only {most:.0f} kcal, below the energy minimum"
    return None


def calculate_targets(bundle: PatientDataBundle, request: GenerationRequest, protocol: TargetProtocol,
                      now: datetime) -> TargetSet | TargetCalculationRefused:
    """Targets for an existing request (its slots must be the protocol's slots)."""
    slots = [s.slot_id for s in request.slot_configuration.slots]
    lacking = [s for s in slots if s not in protocol.slot_distribution]
    if lacking:
        return TargetCalculationRefused("slot_distribution_missing",
                                        "the protocol gives no fraction for slot(s) " + ", ".join(lacking))
    return calculate_for_plan(bundle, protocol, start_date=request.start_date, end_date=request.end_date,
                              data_use=request.data_use, slots=slots)


def calculate_for_plan(bundle: PatientDataBundle, protocol: TargetProtocol, *, start_date: date, end_date: date,
                       data_use: str, slots: list[str] | None = None) -> TargetSet | TargetCalculationRefused:
    """DETERMINISTIC: the same patient data, protocol and plan dates always give the same target set (its id does not
    depend on the request, and it is stamped with the protocol's release time) - so a later meal replacement can
    re-derive exactly the targets the plan was made with. Slots: the protocol's slots unless given."""
    slots = list(protocol.slot_distribution) if slots is None else slots
    missing = [name for name, f in (("date_of_birth", bundle.date_of_birth), ("sex", bundle.sex),
                                    ("height", bundle.height), ("weight", bundle.weight))
               if f.status != "provided" or f.value is None]
    if missing:
        return TargetCalculationRefused("patient_data_missing",
                                        "targets need " + ", ".join(missing) + " (never assumed)")
    future = [name for name in ("height", "weight")
              if getattr(bundle, name).measured_on > last_measurement_day(bundle)]
    if future:
        return TargetCalculationRefused("patient_data_invalid", ", ".join(future) + " measured in the future")
    age = age_on(bundle.date_of_birth.value, start_date)
    if not protocol.min_age_years <= age <= protocol.max_age_years:
        return TargetCalculationRefused("age_outside_protocol",
                                        f"age {age} is outside the protocol range "
                                        f"{protocol.min_age_years}-{protocol.max_age_years}")
    lacking = [s for s in slots if s not in protocol.slot_distribution]
    if lacking:
        return TargetCalculationRefused("slot_distribution_missing",
                                        "the protocol gives no fraction for slot(s) " + ", ".join(lacking))
    share = sum(protocol.slot_distribution[s] for s in slots)
    if abs(share - 1.0) > 0.001:
        return TargetCalculationRefused("slot_distribution_invalid",
                                        f"the fractions of the requested slots sum to {share:.3f}, not 1")
    w, h, sex = bundle.weight.value, bundle.height.value, bundle.sex.value
    b = bmi(w, h)
    energy = resting_energy(protocol.bmr_equation, sex, w, h, age) * protocol.activity_factor
    band = next((x for x in protocol.bmi_bands if x.bmi_from <= b < x.bmi_to), None)
    if band is not None:
        energy *= band.energy_factor
    if energy <= 0:
        return TargetCalculationRefused("energy_not_positive", "the protocol yields no positive energy target")
    carbohydrate = (energy * protocol.carbohydrate_percent_of_energy / 100.0 / KCAL_PER_G_CARBOHYDRATE
                    if protocol.carbohydrate_percent_of_energy is not None else protocol.carbohydrate_grams_per_day)
    try:
        tol = protocol.tolerance_percent
        daily = {"energy_kcal": _range(energy, tol), "carbohydrate_g": _range(carbohydrate, tol)}
        per_slot = {s: {"energy_kcal": _range(energy * protocol.slot_distribution[s], tol),
                        "carbohydrate_g": _range(carbohydrate * protocol.slot_distribution[s], tol)} for s in slots}
        for nutrient, rule in (("protein_g", protocol.protein), ("fat_g", protocol.fat)):
            if rule is None:
                continue
            grams = rule.grams(nutrient, energy, w)
            daily[nutrient] = rule.range_for(grams, tol)
            if rule.applies_to == "day_and_meals":
                for s in slots:
                    per_slot[s][nutrient] = rule.range_for(grams * protocol.slot_distribution[s], tol)
        contradiction = _energy_contradiction(daily)
        if contradiction:
            return TargetCalculationRefused("macronutrients_contradict_energy", contradiction)
        synthetic = data_use == "synthetic_test"
        return TargetSet(
            target_set_id=f"calc-{protocol.protocol_id}-{protocol.version.replace('.', '-')}"[:64], version="1.0.0",
            patient_id=bundle.patient_id, data_use=data_use, effective_from=start_date,
            effective_until=end_date, daily=daily, per_slot=per_slot,
            provenance=TargetProvenance(
                kind="synthetic_test" if synthetic else "approved_method",
                supplied_by=("test-" + protocol.protocol_id)[:64] if synthetic else protocol.protocol_id,
                supplier_role="test" if synthetic else "approved_method",
                source=f"{protocol.protocol_id}@{protocol.version}: {protocol.bmr_equation}; BMI {b:.1f}; age {age}"[:200],
                source_reference=protocol_reference(protocol.sha256), recorded_at=protocol.released_at,
                approval_status="synthetic_test" if synthetic else "released",
                method_id=None if synthetic else protocol.protocol_id,
                method_version=None if synthetic else protocol.version))
    except ValidationError:            # e.g. an amount that rounds to 0 g: refused, never raised to the service
        return TargetCalculationRefused("targets_not_usable", "the protocol gives a target outside the possible range")


def with_calculated_targets(bundle: PatientDataBundle, request: GenerationRequest, protocol: TargetProtocol | None,
                            now: datetime) -> tuple[PatientDataBundle, TargetCalculationRefused | None]:
    return with_plan_targets(bundle, protocol, start_date=request.start_date, end_date=request.end_date,
                             data_use=request.data_use, slots=[s.slot_id for s in request.slot_configuration.slots])


def with_plan_targets(bundle: PatientDataBundle, protocol: TargetProtocol | None, *, start_date: date, end_date: date,
                      data_use: str, slots: list[str] | None = None
                      ) -> tuple[PatientDataBundle, TargetCalculationRefused | None]:
    """Entered (submitted) targets always win. Without them, and with a protocol, the targets are calculated and put
    into the bundle - BEFORE the snapshot is taken, so the plan's audit record contains them. A refused calculation
    leaves the bundle unchanged (generation then refuses: targets missing) and returns the reason."""
    if bundle.nutrition_targets.status == "provided" or protocol is None:
        return bundle, None
    result = calculate_for_plan(bundle, protocol, start_date=start_date, end_date=end_date, data_use=data_use,
                                slots=slots)
    if isinstance(result, TargetCalculationRefused):
        return bundle, result
    from .contracts import TargetsField
    field = TargetsField(status="provided", target_set=result, source=f"calculated: {protocol.protocol_id}"[:120])
    return bundle.model_copy(update={"nutrition_targets": field}), None
