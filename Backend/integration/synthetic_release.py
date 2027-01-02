"""A SYNTHETIC release for the integration tests: the candidate foods and templates of the ML repository with MADE-UP
policy values. Never real data, never clinical: it is registered only inside the test process that calls register().
The production registries in the ML library are EMPTY and stay empty; without this every plan is refused.
"""
from __future__ import annotations

import sys
from pathlib import Path


def release_files(folder: Path, substitutions=(), arabic_names=False, dietary_attributes=None, treat_all_foods_as_approved=False, **policy) -> dict:
    """Build the three release files in ``folder``. ``policy`` overrides the synthetic policy; ``substitutions`` adds
    rules (keyword dicts) with a made-up reviewer; ``arabic_names``: True gives every food and meal a made-up Arabic name, a dict (id -> name) is used as it is;
    ``dietary_attributes`` (food -> restriction -> compatible / incompatible) is made up by the caller as well.
    ``treat_all_foods_as_approved``: SYNTHETIC, only for the phone used by hand. Nobody approved a food: the copy in memory says so,
    and the candidate files do not change. Without it, the foods added after the first 39 are left out, as in a real release.
    Withdrawn foods and meals (fava beans) are left out in every case."""
    import dms_ml
    from dms_ml.meal_plan.release import build_release
    tests = Path(dms_ml.__file__).resolve().parents[1] / "tests"
    sys.path.insert(0, str(tests))
    try:
        import test_release as rel
    finally:
        sys.path.remove(str(tests))
    who = "synthetic-reviewer"
    rules = tuple(dict(source="SYNTHETIC integration-test rule", reviewed_by=who, reviewed_at="2026-12-28", **s)
                  for s in substitutions)
    names = {f.canonical_id: f"طعام تجريبي {n}" for n, f in enumerate(rel.ALL.foods)} | \
        {d.template_id: f"وجبة تجريبية {n}" for n, d in enumerate(rel.ALL_DEFS)} if arabic_names is True else arabic_names or {}
    foods = rel.ALL
    if treat_all_foods_as_approved:
        foods = foods.model_copy(update={"foods": tuple(f.model_copy(update={"approval_status": "approved"}) for f in foods.foods)})
    res = build_release(rel.settings(policy={**rel.SYNTHETIC_POLICY, **policy}, substitutions=rules,
                                     **rel.stated(arabic_names=names, dietary_attributes=dietary_attributes or {})),
                        foods, rel.ALL_EVID, rel.ALL_DEFS, rel.PROP, reviewers={who: "SYNTHETIC: exists only in this test"})
    out = {}
    for name, obj in (("CATALOGUE", res.catalogue), ("TEMPLATE_REGISTRY", res.registry), ("POLICY", res.policy)):
        path = folder / f"{name}.json"
        path.write_text(obj.model_dump_json(), encoding="utf-8")
        out[name] = (path, obj)
    return out


def register(files: dict, setenv, setitem) -> None:
    """Pin and register a release in THIS process. ``setenv(name, value)`` and ``setitem(table, key, value)`` are the
    caller's (pytest's monkeypatch, or the test server's own environment)."""
    from dms_ml.meal_plan import catalogue, policy, templates
    tables = {"CATALOGUE": (catalogue.PRODUCTION_CATALOGUES, "catalogue_id"),
              "TEMPLATE_REGISTRY": (templates.PRODUCTION_TEMPLATE_REGISTRIES, "registry_id"),
              "POLICY": (policy.PRODUCTION_POLICIES, "policy_id")}
    for key, (path, obj) in files.items():
        setenv(f"DMS_GMP_{key}_PATH", str(path))
        setenv(f"DMS_GMP_{key}_SHA256", obj.sha256)
        setitem(tables[key][0], getattr(obj, tables[key][1]), (obj.version, obj.sha256))
