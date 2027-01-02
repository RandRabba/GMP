#!/usr/bin/env python3
"""Build and verify a GMP release (catalogue + templates + policy) from the validated candidate data.

    python scripts/build_release.py <settings.json> <new output folder>

Refuses (exit 1) and lists every missing / invalid setting. On success writes, to a NEW folder (never overwritten):
catalogue.json, templates.json, policy.json, release_manifest.json - and prints the three release-registry lines and
the six GMP Backend environment variables (path + SHA-256) to set. Nothing in the repository is changed.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic import ValidationError  # noqa: E402

from dms_ml.meal_plan.allergen_evidence import AllergenEvidenceSet, combine_evidence  # noqa: E402
from dms_ml.meal_plan.catalogue import strict_json  # noqa: E402
from dms_ml.meal_plan.catalogue_candidate import CandidateCatalogue, combine_catalogues  # noqa: E402
from dms_ml.meal_plan.catalogue_recipes import RecipeDefinition  # noqa: E402
from dms_ml.meal_plan.contracts import setting_problems  # noqa: E402
from dms_ml.meal_plan.policy_proposal import PolicyProposal  # noqa: E402
from dms_ml.meal_plan.release import ReleaseRefused, ReleaseSettings, build_release  # noqa: E402


CANDIDATE_FILES = ("gmp_candidate_catalogue_v1", "gmp_candidate_catalogue_sr_legacy_v1",
                   "gmp_candidate_catalogue_foundation_additions_v1")
EVIDENCE_FILES = ("gmp_allergen_evidence_candidate_v1", "gmp_allergen_evidence_additions_v1")
MEAL_FILES = ("template_definitions_draft", "template_definitions_draft_local_meals")


def load_inputs():
    read = lambda rel: (ROOT / rel).read_text(encoding="utf-8")       # noqa: E731
    return (combine_catalogues(*(CandidateCatalogue.model_validate_json(read(f"data/candidate_catalogue/{name}.json"))
                                 for name in CANDIDATE_FILES)),
            combine_evidence(*(AllergenEvidenceSet.model_validate_json(read(f"data/allergen_evidence/{name}.json"))
                               for name in EVIDENCE_FILES)),
            [RecipeDefinition.model_validate(d) for name in MEAL_FILES for d in json.loads(read(f"data/phase3_drafts/{name}.json"))],
            PolicyProposal.model_validate_json(read("data/candidate_policy/gmp_policy_proposal_v1.json")))


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        settings = strict_json(Path(argv[0]).read_bytes())
        if not isinstance(settings, dict):
            raise ValueError("not a JSON object")
    except (OSError, ValueError) as exc:
        print(json.dumps({"refused": [f"the settings cannot be read: {exc}"]}, indent=1))
        return 1
    raw = {k: v for k, v in settings.items() if not k.startswith("_")}
    problems = [f"{k} is not set" for k in ("released_by", "released_at") if raw.get(k) in (None, "")]
    if problems:
        print(json.dumps({"refused": problems}, indent=1))
        return 1
    try:
        checked = ReleaseSettings.model_validate(raw)
        if checked.released_at > datetime.now(timezone.utc) + timedelta(days=1):
            raise ReleaseRefused(["released_at is in the future"])
        result = build_release(checked, *load_inputs())
    except ValidationError as exc:
        print(json.dumps({"refused": setting_problems(exc)}, indent=1))
        return 1
    except ReleaseRefused as exc:
        print(json.dumps({"refused": exc.problems}, indent=1))
        return 1
    out = Path(argv[1])
    out.mkdir(parents=True, exist_ok=False)                             # a NEW folder: never overwrite a release
    files = {"catalogue.json": result.catalogue, "templates.json": result.registry, "policy.json": result.policy}
    for name, obj in files.items():
        (out / name).write_text(obj.model_dump_json(indent=1), encoding="utf-8")
    (out / "release_manifest.json").write_text(json.dumps(result.manifest, indent=1), encoding="utf-8")
    m = result.manifest
    print(json.dumps({"written": str(out), "manifest": m, "registry_lines": {
        "catalogue.PRODUCTION_CATALOGUES": [m["catalogue"]["id"], [m["version"], m["catalogue"]["sha256"]]],
        "templates.PRODUCTION_TEMPLATE_REGISTRIES": [m["registry"]["id"], [m["version"], m["registry"]["sha256"]]],
        "policy.PRODUCTION_POLICIES": [m["policy"]["id"], [m["policy"]["version"], m["policy"]["sha256"]]]},
        "backend_environment": {
            "DMS_GMP_CATALOGUE_PATH": str(out / "catalogue.json"), "DMS_GMP_CATALOGUE_SHA256": m["catalogue"]["sha256"],
            "DMS_GMP_TEMPLATE_REGISTRY_PATH": str(out / "templates.json"),
            "DMS_GMP_TEMPLATE_REGISTRY_SHA256": m["registry"]["sha256"],
            "DMS_GMP_POLICY_PATH": str(out / "policy.json"), "DMS_GMP_POLICY_SHA256": m["policy"]["sha256"]}},
        indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
