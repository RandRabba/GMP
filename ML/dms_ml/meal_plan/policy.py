"""GenerationPolicy: every rule the generator applies that is not a nutrient target - portion limits, variety,
preservation, eligibility, condition / medication handling. Explicit input; nothing here has a default value.

PRODUCTION_POLICIES is EMPTY: portion limits, variety rules, diabetes-type eligibility and condition / medication
rules need clinician / dietitian approval. Tests build synthetic_test policies whose numbers are labelled test values
(they are NOT clinical limits).
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .contracts import (ID, SEMVER, TEST_PREFIX, Contract, DataUse, SettingBool, SettingInt, SettingNumber, UtcDatetime,
                        sha256_of)
from .text_screen import engine_text_problem

POLICY_SCHEMA_VERSION = "1.0.0"


class PolicyApproval(Contract):
    """approved: by a named approver (legacy); released: a released policy version - approved_by is the release id
    (no human approval is needed); synthetic_test: tests only."""
    status: Literal["approved", "released", "synthetic_test"]
    approved_by: str = Field(pattern=ID)
    approved_at: UtcDatetime
    reference: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _v(self):
        if (self.status == "synthetic_test") != self.approved_by.startswith(TEST_PREFIX):
            raise ValueError("synthetic_test approvals name a 'test-' approver (and only they do)")
        return self


class PortionRules(Contract):
    """Scale = planned amount / template reference amount (new meals). Adjustment = new / original amount
    (portion adjustment of a confirmed meal). Amounts are rounded to amount_step in the food's unit."""
    min_scale: SettingNumber = Field(gt=0, le=1)
    max_scale: SettingNumber = Field(ge=1, le=5)
    scale_step: SettingNumber = Field(gt=0, le=1)
    amount_step: SettingNumber = Field(gt=0, le=100)
    min_adjustment: SettingNumber = Field(gt=0, le=1)
    max_adjustment: SettingNumber = Field(ge=1, le=5)


class VarietyRules(Contract):
    window_days: SettingInt = Field(ge=1, le=90)
    max_uses_in_window: SettingInt = Field(ge=1, le=90)


class PreservationRules(Contract):
    enabled: SettingBool
    accept_estimated_portions: SettingBool = Field(description="may confirmed meals whose portions are photo "
                                                               "estimates / typed amounts be preserved? (a clinical/product decision)")
    max_history_meals_per_type: SettingInt = Field(ge=0, le=20)


class GenerationPolicy(Contract):
    schema_version: Literal["1.0.0"] = POLICY_SCHEMA_VERSION
    policy_id: str = Field(pattern=ID)
    version: str = Field(pattern=SEMVER)
    data_use: DataUse
    approval: PolicyApproval
    portion: PortionRules
    variety: VarietyRules
    preservation: PreservationRules
    eligible_diabetes_types: tuple[Literal["type1", "type2", "gestational", "prediabetes", "other"], ...] = \
        Field(min_length=1)
    required_patient_fields: tuple[Literal["date_of_birth", "sex", "height", "weight"], ...]
    require_known_conditions: SettingBool
    condition_rules: dict[str, Literal["no_dietary_rule_needed", "block"]]
    require_known_medications: SettingBool
    medication_rule: Literal["block_when_active", "approved_no_rule_needed"]
    require_known_restrictions: SettingBool
    allow_ambiguous_basis: SettingBool
    max_candidates_per_slot: SettingInt = Field(ge=1, le=50)
    max_search_steps: SettingInt = Field(ge=100, le=2_000_000)
    disclaimers: tuple[str, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _v(self):
        if (self.data_use == "synthetic_test") != (self.approval.status == "synthetic_test"):
            raise ValueError("synthetic_test policies carry a synthetic_test approval (and only they do)")
        for d in self.disclaimers:
            if engine_text_problem(d):
                raise ValueError("disclaimers must not contain medication language or safety / health claims")
        return self

    @property
    def sha256(self) -> str:
        return sha256_of(self)


# {policy_id: (version, sha256)} - the RELEASE registry: EMPTY until a policy with real values is released.
PRODUCTION_POLICIES: dict[str, tuple[str, str]] = {}


def is_production_policy(policy: GenerationPolicy) -> bool:
    return policy.data_use == "production" and policy.approval.status in ("approved", "released") \
        and PRODUCTION_POLICIES.get(policy.policy_id) == (policy.version, policy.sha256)
