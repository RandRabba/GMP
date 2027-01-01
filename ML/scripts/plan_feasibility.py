#!/usr/bin/env python3
"""EXPERIMENT: for how many synthetic cases can the candidate foods and draft meals fill a complete, validated plan?

    python scripts/plan_feasibility.py <experiment.json> [--out <new file.json>] [--processes 4]

The values in an experiment are NOT approved, whatever they are, and a good result does not make them suitable: the tool
counts plans and says nothing about nutrition, and it recommends no setting. Example: data/experiments/.

* Every setting has to be stated; nothing has a default. "vary" lists alternatives for policy settings: each combination
  of them is one row of the result. "cases" lists the targets; every combination is one synthetic patient.
* Engine, release builder and independent validator are the ones the service uses. Everything is marked synthetic_test, so
  nothing here can be registered or pinned, and no file of the repository is changed.
* The same experiment always gives the same result. --out keeps every case, successful or not, with its reason.
* "search_limit_reached" means that no plan was found within max_search_steps, not that none exists.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import sys
from collections import Counter
from datetime import date, datetime, timezone
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from pydantic import ValidationError  # noqa: E402

from build_release import load_inputs  # noqa: E402
from dms_ml.meal_plan import contracts as c  # noqa: E402
from dms_ml.meal_plan.assessment import slot_configuration_for  # noqa: E402
from dms_ml.meal_plan.catalogue import FoodCatalogue, strict_json  # noqa: E402
from dms_ml.meal_plan.generator import generate_meal_plan  # noqa: E402
from dms_ml.meal_plan.policy import GenerationPolicy  # noqa: E402
from dms_ml.meal_plan.release import ReleaseRefused, ReleaseSettings, build_release  # noqa: E402
from dms_ml.meal_plan.templates import TemplateRegistry  # noqa: E402

STATUS = "EXPERIMENTAL - NOT APPROVED"
NOTICE = ("EXPERIMENTAL - NOT APPROVED. Synthetic patients, unapproved values. This counts plans only: it is no "
          "recommendation, no approval and no evidence for a requirement score.")
RELEASE = ("alternative_energy", "allergen_absence_basis", "include_draft_template_amounts")
CASES = ("energy_kcal", "carbohydrate_percent_of_energy", "meal_shares", "tolerance_percent", "duration_days", "allergies",
         "restrictions")
FIELDS = {"status", "experiment_id", "purpose", "release", "policy", "vary", "cases"}
MAX_RUNS = 5000
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
PATIENT, WHO = "test-experiment-patient", "test-experiment"


def problems_of(x) -> list[str]:
    """Everything that is missing or unknown in the experiment file."""
    if not isinstance(x, dict):
        return ["the experiment is not a JSON object"]
    x = {k: v for k, v in x.items() if not k.startswith("_")}
    p = [f"{k} is missing" for k in sorted(FIELDS - x.keys())] + [f"{k} is not a known field" for k in sorted(x.keys() - FIELDS)]
    if x.get("status") != STATUS:
        p.append(f"status must be exactly {STATUS!r}")
    for name, wanted in (("release", RELEASE), ("cases", CASES)):
        part = x.get(name)
        if not isinstance(part, dict):
            p.append(f"{name} must be an object")
            continue
        p += [f"{name}.{k} is missing" for k in wanted if part.get(k) is None]
        p += [f"{name}.{k} is not known" for k in part if k not in wanted]
    for name in ("policy", "vary"):
        if not isinstance(x.get(name), dict):
            p.append(f"{name} must be an object")
    if p:
        return p
    p += [f"cases.{k} must be a list with at least one entry" for k in CASES if not isinstance(x["cases"][k], list) or not x["cases"][k]]
    p += [f"vary.{k} must be a list with at least one entry" for k, v in x["vary"].items() if not isinstance(v, list) or not v]
    p += [f"{k} is stated in policy and in vary" for k in x["vary"] if x["policy"].get(k) is not None]
    if not p and (n := len(variants(x)) * len(cases(x))) > MAX_RUNS:
        p.append(f"{n} runs; at most {MAX_RUNS} are possible")
    return p


def variants(x) -> list[dict]:
    return [dict(zip(x["vary"], v)) for v in itertools.product(*x["vary"].values())]


def cases(x) -> list[dict]:
    return [dict(zip(CASES, v)) for v in itertools.product(*(x["cases"][k] for k in CASES))]


def inputs_for(x, variant):
    """Catalogue, meals and policy as the real release builder makes them, then marked as test data."""
    settings = ReleaseSettings(release_id="experiment", version="0.0.0", released_by="experiment", released_at=NOW, **x["release"],
                               policy={**{k: v for k, v in x["policy"].items() if v is not None}, **variant})
    made = build_release(settings, *load_inputs())
    review = {"status": "synthetic_test", "reviewed_by": WHO}
    registry = made.registry.model_dump()
    for t in registry["templates"]:
        t.update(data_use="synthetic_test", approval="test_only", review=review)
        t["categories"] = [{**k, **review} for k in t["categories"]]
    policy = {**made.policy.model_dump(), "data_use": "synthetic_test",
              "approval": {"status": "synthetic_test", "approved_by": WHO, "approved_at": NOW, "reference": STATUS}}
    return (FoodCatalogue.model_validate({**made.catalogue.model_dump(), "data_use": "synthetic_test"}),
            TemplateRegistry.model_validate({**registry, "data_use": "synthetic_test"}), GenerationPolicy.model_validate(policy))


def targets_for(case) -> c.TargetSet:
    tol = case["tolerance_percent"] / 100
    energy = case["energy_kcal"]
    carbohydrate = energy * case["carbohydrate_percent_of_energy"] / 100 / 4                       # 4 kcal per gram
    around = lambda v: c.NutrientRange(minimum=round(v * (1 - tol), 1), maximum=round(v * (1 + tol), 1))  # noqa: E731
    part = lambda f: {"energy_kcal": around(energy * f), "carbohydrate_g": around(carbohydrate * f)}      # noqa: E731
    shares = case["meal_shares"]
    if abs(sum(shares.values()) - 1) > 0.001:
        raise ValueError("meal_shares do not add up to 1")
    return c.TargetSet(target_set_id="test-experiment-targets", version="0.0.0", patient_id=PATIENT, data_use="synthetic_test",
                       effective_from=NOW.date(), daily=part(1), per_slot={s: part(f) for s, f in shares.items()},
                       provenance=c.TargetProvenance(kind="synthetic_test", supplied_by=WHO, supplier_role="test", source=STATUS,
                                                     recorded_at=NOW, approval_status="synthetic_test"))


def request_and_snapshot(case, policy):
    """A synthetic patient whose data are complete; the invented age, height and weight do not change the targets."""
    ts, given = targets_for(case), {"status": "provided", "source": WHO}
    allergies = tuple(case["allergies"])
    bundle = c.PatientDataBundle(
        patient_id=PATIENT, generated_at=NOW, source=WHO, date_of_birth={**given, "value": date(1970, 1, 1)},
        sex={**given, "value": "female"}, diabetes_type={**given, "value": policy.eligible_diabetes_types[0]},
        height={**given, "value": 165, "unit": "cm", "measured_on": NOW.date()},
        weight={**given, "value": 70, "unit": "kg", "measured_on": NOW.date()},
        allergies={**given, **({"allergens": allergies} if allergies else {"confirmed_none": True})},
        conditions=given, medications=given, dietary_restrictions={**given, "items": tuple(case["restrictions"])},
        glucose_readings={**given, "window_days": 90}, confirmed_meals=given,
        nutrition_targets={**given, "target_set": ts})
    request = c.GenerationRequest(request_id="test-experiment-1", patient_id=PATIENT, requested_at=NOW, duration_days=case["duration_days"],
                                  start_date=NOW.date(), time_zone="Asia/Bahrain", data_use="synthetic_test",
                                  slot_configuration=slot_configuration_for(ts))
    return request, c.make_snapshot(bundle, request_id=request.request_id, created_at=NOW)


_JOB: dict = {}


def _start(x):
    _JOB.update(x=x, variants=variants(x), cases=cases(x), inputs={})


def _run(job) -> tuple[bool, list[str]]:
    v, n = job
    if v not in _JOB["inputs"]:
        _JOB["inputs"][v] = inputs_for(_JOB["x"], _JOB["variants"][v])
    catalogue, registry, policy = _JOB["inputs"][v]
    request, snapshot = request_and_snapshot(_JOB["cases"][n], policy)
    out = generate_meal_plan(request=request, snapshot=snapshot, catalogue=catalogue, registry=registry, policy=policy, now=NOW)
    if isinstance(out, c.MealPlan):                                                 # returned only after its validation
        return True, []
    return False, sorted({f"{out.stage}: {r.code}" + (f" ({r.field})" if r.field else "") for r in out.reasons})


def evaluate(x, processes: int = 1) -> dict:
    """The whole result. Raises ReleaseRefused / ValidationError / ValueError for values the engine does not accept."""
    all_variants, all_cases = variants(x), cases(x)
    policies = [inputs_for(x, v)[2] for v in all_variants]                          # every problem before the long part
    for case in all_cases:
        request_and_snapshot(case, policies[0])
    jobs = list(itertools.product(range(len(all_variants)), range(len(all_cases))))
    if processes > 1:
        with Pool(processes, _start, (x,)) as pool:
            done = pool.map(_run, jobs, chunksize=4)
    else:
        _start(x)
        done = [_run(j) for j in jobs]
    rows = []
    for v, variant in enumerate(all_variants):
        mine = [{**case, "plan": ok, "reasons": why} for (w, n), (ok, why) in zip(jobs, done) if w == v for case in [all_cases[n]]]
        rows.append({"experimental_values": variant, "successful": sum(m["plan"] for m in mine),
                     "unsuccessful": sum(not m["plan"] for m in mine),
                     "reasons": dict(Counter(r for m in mine for r in m["reasons"]).most_common()), "cases": mine})
    inputs = {}
    for name in ("candidate_catalogue/gmp_candidate_catalogue_v1.json",
                 "candidate_catalogue/gmp_candidate_catalogue_sr_legacy_v1.json", "phase3_drafts/template_definitions_draft.json",
                 "allergen_evidence/gmp_allergen_evidence_candidate_v1.json"):       # line ends differ between checkouts
        inputs[name] = hashlib.sha256((ROOT / "data" / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return {"notice": NOTICE, "experiment": x, "inputs_sha256": inputs, "cases_per_row": len(all_cases), "rows": rows}


def table(result) -> str:
    """Counts per combination of values, split by tolerance, and why cases failed."""
    tolerances = result["experiment"]["cases"]["tolerance_percent"]
    lines = [NOTICE, "", f"Cases for each row: {result['cases_per_row']}. Plans / cases, by tolerance:", "",
             "| Experimental values | " + " | ".join(f"{t:g}%" for t in tolerances) + " | Successful | Unsuccessful |",
             "|---" * (len(tolerances) + 3) + "|"]
    for row in result["rows"]:
        by = [[m["plan"] for m in row["cases"] if m["tolerance_percent"] == t] for t in tolerances]
        name = ", ".join(f"{k} = {json.dumps(v)}" for k, v in row["experimental_values"].items()) or "as stated"
        lines.append(f"| {name} | " + " | ".join(f"{sum(b)} / {len(b)}" for b in by) + f" | {row['successful']} | {row['unsuccessful']} |")
    lines += ["", "Why cases had no plan (a case can have several reasons):", ""]
    total = sum((Counter(r["reasons"]) for r in result["rows"]), Counter())
    return "\n".join(lines + ([f"- {n} x {why}" for why, n in total.most_common()] or ["- every case had a plan"]))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("--out", type=Path, help="a NEW file for every case; never inside the library's data folder")
    parser.add_argument("--processes", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args(argv)
    try:
        x = strict_json(args.experiment.read_bytes())
        found = problems_of(x)
        if args.out and (args.out.exists() or (ROOT / "data").resolve() in args.out.resolve().parents):
            found.append("--out must be a new file outside the library's data folder")
        if not found:
            result = evaluate(x, args.processes)
    except ReleaseRefused as exc:
        found = exc.problems
    except ValidationError as exc:
        found = c.setting_problems(exc)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        found = [f"the experiment cannot be used: {exc}"]
    if found:
        print(json.dumps({"refused": found}, indent=1))
        return 1
    if args.out:
        args.out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    print(table(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
