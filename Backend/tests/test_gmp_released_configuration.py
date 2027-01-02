"""END-TO-END without any approval: a RELEASED configuration (catalogue + templates + policy built by
dms_ml.meal_plan.release from the real candidate data, SYNTHETIC release settings), loaded exactly as in production
(files pinned by path + SHA-256, listed in the release registries) by production_engine_config(), generates a
PRODUCTION-mode plan through the API for a synthetic patient with entered, submitted (not approved) targets.
Nothing is written to the repositories; the registries are patched for this test only."""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from dms_ml.meal_plan import catalogue as catmod  # noqa: E402
from dms_ml.meal_plan import policy as polmod  # noqa: E402
from dms_ml.meal_plan import templates as tplmod  # noqa: E402
from dms_ml.meal_plan.contracts import AllergyField, NutrientRange, TargetProvenance, TargetSet, TargetsField  # noqa
from app.gmp.meal_plans import orchestrator  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from test_gmp_meal_replacement import A, H, env  # noqa: E402,F401

import dms_ml  # noqa: E402

ML_ROOT = Path(dms_ml.__file__).resolve().parents[1]
NOW = datetime(2027, 1, 3, 9, 0, tzinfo=timezone.utc)


def _release(tmp_path, **settings):
    sys.path.insert(0, str(ML_ROOT / "tests"))
    import test_release as rel_tests            # the ML repository's SYNTHETIC release settings
    from dms_ml.meal_plan.release import build_release
    res = build_release(rel_tests.settings(**settings), rel_tests.ALL, rel_tests.EVID, rel_tests.ALL_DEFS, rel_tests.PROP)
    files = {}
    for name, obj in (("catalogue", res.catalogue), ("templates", res.registry), ("policy", res.policy)):
        p = tmp_path / f"{name}.json"
        p.write_text(obj.model_dump_json(), encoding="utf-8")
        files[name] = (p, obj)
    return files


def _production_bundle(uid, allergies=None):
    R = lambda lo, hi: NutrientRange(minimum=lo, maximum=hi)          # noqa: E731
    prov = TargetProvenance(kind="clinician_entered", supplied_by="dr-synthetic", supplier_role="clinician",
                            source="SYNTHETIC entered targets", recorded_at=NOW, approval_status="pending_approval")
    ts = TargetSet(target_set_id="synthetic-prod-targets", version="1.0.0", patient_id=uid, data_use="production",
                   effective_from=date(2026, 12, 1), daily={"energy_kcal": R(900, 2300), "carbohydrate_g": R(80, 300)},
                   per_slot={"breakfast": {"energy_kcal": R(250, 500), "carbohydrate_g": R(20, 70)},
                             "lunch": {"energy_kcal": R(300, 750), "carbohydrate_g": R(25, 90)},
                             "dinner": {"energy_kcal": R(300, 750), "carbohydrate_g": R(25, 90)}},
                   provenance=prov)
    b = fx.bundle(uid).model_copy(update={"nutrition_targets": TargetsField(status="provided", target_set=ts)})
    if allergies:
        b = b.model_copy(update={"allergies": AllergyField(status="provided", allergens=tuple(allergies))})
    return b


def _load(files, monkeypatch):
    """Pin and register the files as a deployment would, and load them with the REAL production loader."""
    cat, reg, pol = files["catalogue"][1], files["templates"][1], files["policy"][1]
    for var, key in (("CATALOGUE", "catalogue"), ("TEMPLATE_REGISTRY", "templates"), ("POLICY", "policy")):
        monkeypatch.setenv(f"DMS_GMP_{var}_PATH", str(files[key][0]))
        monkeypatch.setenv(f"DMS_GMP_{var}_SHA256", files[key][1].sha256)
    monkeypatch.setitem(catmod.PRODUCTION_CATALOGUES, cat.catalogue_id, (cat.version, cat.sha256))
    monkeypatch.setitem(tplmod.PRODUCTION_TEMPLATE_REGISTRIES, reg.registry_id, (reg.version, reg.sha256))
    monkeypatch.setitem(polmod.PRODUCTION_POLICIES, pol.policy_id, (pol.version, pol.sha256))
    engine = orchestrator.production_engine_config()                   # the REAL production loader
    assert engine.data_use == "production" and engine.catalogue is not None and engine.registry is not None \
        and engine.policy is not None
    return engine


def test_a_released_configuration_generates_production_plans_without_any_approval(env, tmp_path, monkeypatch):
    files = _release(tmp_path)
    cat = files["catalogue"][1]
    engine = _load(files, monkeypatch)
    app.dependency_overrides[r.get_engine_config] = lambda: engine
    c = env["client"]
    assert c.get("/gmp/health").json()["production_inputs_ready"] is True
    env["source"].bundles[A] = _production_bundle(A)
    res = c.post("/gmp/meal-plans", json={"request_id": "req-prod-0001", "duration_days": 7,
                                          "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"}, headers=H(A))
    assert res.status_code == 201, res.text
    plan = res.json()["plan"]
    assert plan["validation"]["passed"] and len(plan["days"]) == 7
    used = {it["food_ref"] for d in plan["days"] for s in d["slots"] for it in s["meal"]["items"]}
    assert used and used <= set(cat.foods)                             # only released foods


def test_released_arabic_names_reach_the_patient_with_the_plan_and_the_meal_choices(env, tmp_path, monkeypatch):
    """SYNTHETIC names. A released template used to lose its Arabic name here, because only "reviewed" was accepted."""
    plain = _release(tmp_path)
    foods, meals = plain["catalogue"][1].foods, plain["templates"][1].templates
    missing = meals[0].template_id                                                 # stays English, nothing is invented
    ar = {**{r: f"طعام تجريبي {n}" for n, r in enumerate(foods)},
          **{t.template_id: f"وجبة تجريبية {n}" for n, t in enumerate(meals) if t.template_id != missing}}
    source = {"name": "SYNTHETIC names", "version": "1", "licence": "SYNTHETIC: no real data", "supplied_by": "test file"}
    engine = _load(_release(tmp_path, arabic_names=ar, sources={"synthetic": source},
                            arabic_name_sources=dict.fromkeys(ar, "synthetic")), monkeypatch)
    app.dependency_overrides[r.get_engine_config] = lambda: engine
    env["source"].bundles[A] = _production_bundle(A)
    c = env["client"]
    res = c.post("/gmp/meal-plans", json={"request_id": "req-prod-ar01", "duration_days": 7,
                                          "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"}, headers=H(A))
    assert res.status_code == 201, res.text
    active = c.get("/gmp/meal-plans/active", headers=H(A)).json()
    for answer in (res.json(), active):
        assert answer["meal_names"] and all(n["name_en"] and n["name_ar"] == ar.get(n["template_id"])
                                            for n in answer["meal_names"])
        assert answer["plan"]["foods"] and all(f["name_en"] and f["name_ar"] == ar[ref]
                                               for ref, f in answer["plan"]["foods"].items())
    choices = c.get(f"/gmp/meal-plans/{active['plan']['plan_id']}/replacements/meals?day_index=1&slot_id=lunch",
                    headers=H(A)).json()["meals"]
    assert choices and all(m["name_ar"] == ar.get(m["template_id"]) for m in choices)
    assert missing in {m["template_id"] for m in choices}


def test_the_projects_own_arabic_names_reach_the_patient_and_the_list_of_foods(env, tmp_path, monkeypatch):
    """The names of decision D5-2 in a release with SYNTHETIC settings: the plan, the meal choices and the foods a
    patient can like or dislike carry them, and every English name stays."""
    form = json.loads((ML_ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
    ar, english = form["arabic_names"], _release(tmp_path)
    files = _release(tmp_path, **{k: form[k] for k in ("arabic_names", "sources", "arabic_name_sources")})
    engine = _load(files, monkeypatch)
    app.dependency_overrides[r.get_engine_config] = lambda: engine
    env["source"].bundles[A] = _production_bundle(A)
    c = env["client"]
    foods = {k: f.name_en for k, f in english["catalogue"][1].foods.items()}
    meals = {t.template_id: t.name_en for t in english["templates"][1].templates}
    res = c.post("/gmp/meal-plans", json={"request_id": "req-prod-ar02", "duration_days": 7,
                                          "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"}, headers=H(A))
    assert res.status_code == 201, res.text
    seen = {n["template_id"]: (n["name_en"], n["name_ar"]) for n in res.json()["meal_names"]}
    assert len(seen) > 3 and seen == {k: (meals[k], ar[k]) for k in seen}
    shown = {k: (f["name_en"], f["name_ar"]) for k, f in res.json()["plan"]["foods"].items()}
    assert shown and shown == {k: (foods[k], ar[k]) for k in shown}
    monkeypatch.setenv("DMS_GMP_FOOD_PREFERENCES", "on")
    listed = {f["food_ref"]: (f["name_en"], f["name_ar"]) for f in c.get("/gmp/food-preferences", headers=H(A)).json()["foods"]}
    assert listed == {k: (foods[k], ar[k]) for k in foods} and len(listed) == 39


def test_without_the_release_registry_the_same_files_are_not_used(env, tmp_path, monkeypatch):
    files = _release(tmp_path)
    for var, key in (("CATALOGUE", "catalogue"), ("TEMPLATE_REGISTRY", "templates"), ("POLICY", "policy")):
        monkeypatch.setenv(f"DMS_GMP_{var}_PATH", str(files[key][0]))
        monkeypatch.setenv(f"DMS_GMP_{var}_SHA256", files[key][1].sha256)
    engine = orchestrator.production_engine_config()
    assert engine.catalogue is None and engine.registry is None and engine.policy is None
    monkeypatch.setenv("DMS_GMP_POLICY_SHA256", "0" * 64)                 # a wrong pin is never loaded either
    monkeypatch.setitem(polmod.PRODUCTION_POLICIES, files["policy"][1].policy_id,
                        (files["policy"][1].version, files["policy"][1].sha256))
    assert orchestrator.production_engine_config().policy is None
