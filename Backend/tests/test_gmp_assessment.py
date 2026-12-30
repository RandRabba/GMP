"""GMP patient assessment through the backend: the ML assessment (dms_ml.meal_plan.assessment) exposed to the patient,
used as the first generation step, and never available to a doctor (scope decision D1). SYNTHETIC data and TEST DOUBLES."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from dms_ml.meal_plan.contracts import (AllergyField, DateOfBirthField, NutrientRange, TargetProvenance,  # noqa: E402
                                        TargetsField)
from test_gmp_meal_plans import A, B, H, body, env, make_plan  # noqa: E402,F401

from app.gmp.meal_plans import orchestrator  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402

URL = "/gmp/meal-plans/assessment"
Q = {"duration_days": 7, "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"}


def assessment(env, uid=A, **q):
    res = env["client"].get(URL, params={**Q, **q}, headers=H(uid))
    return res


def with_targets(uid, ts):
    return fx.bundle(uid).model_copy(update={"nutrition_targets": TargetsField(status="provided", target_set=ts)})


# ---------------------------------------------------------------------------------------- patient assessment
def test_complete_patient_assessment_structure(env):
    res = assessment(env)
    assert res.status_code == 200 and res.json()["status"] == "assessed"
    a = res.json()["assessment"]
    assert a["proceed"] is True and a["blocking_issues"] == [] and a["patient_id"] == A
    item = next(i for i in a["items"] if i["field"] == "allergies")
    assert set(item) == {"field", "requirement", "status", "detail"} and item["status"] == "available"
    req = next(x for x in a["requirements"] if x["scope"] == "daily" and x["nutrient"] == "energy_kcal")
    assert req["unit"] == "kcal" and req["source_kind"] == "synthetic_test" and req["target_set"] == "test-targets@1.0.0"
    assert {w["field"] for w in a["warnings"]} >= {"sex", "height", "weight"}        # optional, missing, not used


def test_missing_mandatory_information_blocks(env):
    env["source"].bundles[A] = fx.bundle(A, allergies="unknown", with_targets=False)
    a = assessment(env).json()["assessment"]
    assert a["proceed"] is False
    assert {b["code"] for b in a["blocking_issues"]} == {"allergy_information_missing", "targets_missing"}
    assert a["requirements"] == []                                                   # nothing invented


def test_invalid_optional_information_is_reported_but_does_not_block(env):
    future = fx.NOW.date() + timedelta(days=10)
    env["source"].bundles[A] = fx.bundle(A).model_copy(update={
        "date_of_birth": DateOfBirthField(status="provided", value=future)})
    a = assessment(env).json()["assessment"]
    assert a["proceed"] is True
    assert any(w["field"] == "date_of_birth" and w["status"] == "invalid" for w in a["warnings"])


def test_contradictory_targets_are_reported(env):
    ts = fx.targets(A).model_copy(update={"daily": {"energy_kcal": NutrientRange(minimum=9000),
                                                    "carbohydrate_g": NutrientRange(minimum=60, maximum=200)}})
    env["source"].bundles[A] = with_targets(A, ts)
    a = assessment(env).json()["assessment"]
    assert a["proceed"] is False and a["blocking_issues"][0]["code"] == "targets_invalid"
    assert next(i for i in a["items"] if i["field"] == "nutrition_targets")["status"] == "contradictory"


def test_submitted_targets_need_no_approval_but_production_still_needs_a_released_policy(env):
    prov = TargetProvenance(kind="clinician_entered", supplied_by="dr-1", supplier_role="clinician",
                            source="SYNTHETIC clinic entry", recorded_at=fx.NOW, approval_status="pending_approval")
    ts = fx.targets(A).model_copy(update={"data_use": "production", "provenance": prov})
    env["source"].bundles[A] = with_targets(A, ts)
    app.dependency_overrides[r.get_engine_config] = lambda: orchestrator.EngineConfig(
        data_use="production", catalogue=None, registry=None, policy=None)
    a = assessment(env).json()["assessment"]
    assert a["proceed"] is False
    assert [b["code"] for b in a["blocking_issues"]][:1] == ["policy_not_approved"]
    # 2026-12-28 requirement: no approval step - submitted targets are used as they are
    assert "targets_not_approved" not in {b["code"] for b in a["blocking_issues"]}
    assert next(i for i in a["items"] if i["field"] == "nutrition_targets")["status"] == "available"
    assert {i["requirement"] for i in a["items"] if i["field"] in ("sex", "height")} == {"undetermined"}
    assert all(x["approval_status"] == "pending_approval" for x in a["requirements"])   # never shown as approved


def test_the_backend_invokes_the_ml_assessment_and_does_not_reimplement_it(env, monkeypatch):
    calls = []
    real = orchestrator.ml().assessment.assess_plan_request

    def spy(*a, **k):
        calls.append(k["duration_days"])
        return real(*a, **k)
    monkeypatch.setattr(orchestrator.ml().assessment, "assess_plan_request", spy)
    assert assessment(env).status_code == 200 and calls == [7]
    make_plan(env)
    assert calls == [7, 7]                                                           # generation assesses first
    app_dir = Path(orchestrator.__file__).resolve().parents[2]
    for p in app_dir.rglob("*.py"):
        text = p.read_text(encoding="utf-8")
        for rule in ("allergy_information_missing", "targets_missing", "diabetes_type_missing", "target_contradictions"):
            assert rule not in text, f"{p.name} re-implements the assessment rule {rule}"


def test_generation_is_refused_with_the_assessment_when_it_fails(env):
    env["source"].bundles[A] = fx.bundle(A, allergies="unknown")
    res = env["client"].post("/gmp/meal-plans", json=body(), headers=H(A))
    j = res.json()
    assert res.status_code == 200 and j["status"] == "refused"
    assert j["assessment"]["proceed"] is False
    assert [x["code"] for x in j["refusal"]["reasons"]] == [x["code"] for x in j["assessment"]["blocking_issues"]]
    assert env["client"].get("/gmp/meal-plans/active", headers=H(A)).status_code == 404


def test_generation_proceeds_when_the_assessment_passes(env):
    assert assessment(env).json()["assessment"]["proceed"] is True
    plan = make_plan(env)
    assert plan["validation"]["passed"] is True


def test_patients_only_ever_get_their_own_assessment(env):
    a = assessment(env, uid=B).json()["assessment"]
    assert a["patient_id"] == B


def test_assessment_error_handling(env):
    env["source"].unavailable = True
    res = assessment(env)
    assert res.status_code == 503 and res.json()["status"] == "retry_later"
    env["source"].unavailable = False
    assert assessment(env, time_zone="Not/AZone").status_code == 422
    assert env["client"].get(URL, params={"duration_days": 10, "start_date": fx.START.isoformat(),
                                          "time_zone": "Asia/Bahrain"}, headers=H(A)).status_code == 422
    assert env["client"].get(URL, params=Q).status_code == 401
    assert env["source"].bundles.pop(A) and assessment(env).status_code == 404       # unknown patient at the source


# ----------------------------------------------------------------- D1: no doctor access to the assessment or to plans
PREVIEW = "/gmp/clinician/patients/{uid}/assessment-preview"


def test_the_only_doctor_routes_of_the_meal_plan_api_are_hold_view_and_clearance():
    paths = {p: set(ops) for p, ops in app.openapi()["paths"].items() if p.startswith("/gmp/")}
    assert {p: m for p, m in paths.items() if "clinician" in p or "/holds" in p} == {
        "/gmp/clinician/patients/{patient_uid}/hold": {"get"}, "/gmp/meal-plans/holds/clear": {"post"}}
    assert not [p for p in paths if "preview" in p]


@pytest.mark.parametrize("path", [PREVIEW, "/gmp/clinician/patients/{uid}/plans/history"])
def test_direct_doctor_access_to_the_preview_and_to_plan_history_is_gone(env, path):
    make_plan(env)                                                       # a snapshot and a plan exist to be leaked
    for headers in (H("doctor1"), H("doctor2"), H(A), {}):               # linked, not linked, the patient, no token
        for method in ("GET", "POST"):
            res = env["client"].request(method, path.format(uid=A), params=Q, headers=headers)
            assert res.status_code == 404 and res.json() == {"detail": "Not Found"}
    assert env["client"].get(f"/gmp/clinician/patients/{A}/hold", headers=H("doctor1")).status_code == 200


def test_a_linked_doctor_cannot_reach_patient_data_through_the_patient_routes(env):
    plan = make_plan(env)
    c, doctor = env["client"], H("doctor1")
    res = c.get(URL, params={**Q, "patient_uid": A, "patient_id": A}, headers=doctor)     # only the caller's own data
    assert res.json().get("assessment", {}).get("patient_id") != A and A not in res.text
    assert c.get("/gmp/meal-plans/active", headers=doctor).status_code == 404
    assert c.get("/gmp/meal-plans/history", headers=doctor).json()["versions"] == []
    base = f"/gmp/meal-plans/{plan['plan_id']}"
    assert c.get(base, headers=doctor).status_code == 404
    meal = {"day_index": 2, "slot_id": "breakfast"}
    for res in (c.get(f"{base}/replacements/meals", params=meal, headers=doctor),
                c.post(f"{base}/replacements/options", json=meal, headers=doctor),
                c.post(f"{base}/replacements/assess", json={**meal, "template_id": "MT-T-B2"}, headers=doctor)):
        assert res.status_code in (404, 409), res.text


def test_the_internal_snapshot_assessment_still_works_without_a_route(env):
    make_plan(env)
    kw = {"duration_days": 7, "start_date": fx.START, "time_zone": "Asia/Bahrain", "engine": fx.engine(), "now": fx.NOW}
    out = orchestrator.assess_snapshot_for_clinician(env["store"], patient_id=A, **kw)
    a = out.extra["assessment"]
    assert out.kind == "assessed" and out.extra["snapshot"]["snapshot_id"]
    assert a.patient_id == A and a.proceed is True and {x.approval_status for x in a.requirements} == {"synthetic_test"}
    assert orchestrator.assess_snapshot_for_clinician(env["store"], patient_id=B, **kw).kind == "not_found"
