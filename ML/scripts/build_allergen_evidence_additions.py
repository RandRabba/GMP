#!/usr/bin/env python3
"""Build the CANDIDATE allergen evidence for the 15 foods added after the first 39 (nothing here is approved).

    python scripts/build_allergen_evidence_additions.py

Writes data/allergen_evidence/gmp_allergen_evidence_additions_v1.json (deterministic; rerunnable). The evidence of the first
39 foods has a file of its own (build_allergen_evidence_candidate.py) and does not change. Methods are the same, word for word.

* PRESENT: the food itself is the allergen (yogurt and feta: milk; both pita breads and bulgur: gluten; tahini: sesame).
* ABSENT as an ingredient: only where the USDA record documents ONE plain commodity (project lead, 2 January 2027). "Plain"
  includes boiled in water, when the record names no other ingredient. Everything else has no statement and stays UNKNOWN.
* Cross-contact is "not assessed". Only the raw orange is fresh produce from USDA Foundation, for which the existing method
  says more.
* The table below was written food by food, with its reason; nothing is derived from a name at run time.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_allergen_evidence_candidate import METHODS, SOURCES  # noqa: E402
from dms_ml.meal_plan.allergen_evidence import (ALLERGEN_GROUPS, AllergenEvidence, AllergenEvidenceSet,  # noqa: E402
                                                EvidenceSource, evidence_problems)
from dms_ml.meal_plan.catalogue_source_usda import load_usda_candidate_sources  # noqa: E402

OUT = ROOT / "data" / "allergen_evidence" / "gmp_allergen_evidence_additions_v1.json"
RECORDED = "2027-01-02"
BY = "GMP engineering team (candidate)"
FOUNDATION = next(s for s in SOURCES if s.source_id == "usda-fdc-foundation-2026-10-29")
SR_LEGACY = EvidenceSource(
    source_id="usda-fdc-sr-legacy-2018-04",
    name="USDA FoodData Central SR Legacy 2018-04 (record identity: description, category)",
    url="https://fdc.nal.usda.gov/download-datasets", licence="CC0 1.0", authority="documented_food_identity",
    supports=("present", "absent"),
    limitations="Last released in April 2018, not updated. " + FOUNDATION.limitations)
PRESENCE, FRESH, PLAIN = "identity-presence-v1", "single-commodity-absence-v1", "single-commodity-absence-no-cross-contact-v1"

#: FDC id -> (group that the food itself is, or None; method for the absence of the other groups, or None; why)
FOODS = {
    171413: (None, PLAIN, "olive oil only"),
    173753: (None, PLAIN, "beans boiled in water, without salt (withdrawn for another reason: dms_ml/meal_plan/withdrawn.py)"),
    173757: (None, PLAIN, "chickpeas boiled in water, without salt"),
    172421: (None, PLAIN, "lentils boiled in water, without salt"),
    169757: (None, PLAIN, "rice cooked in water, unenriched and without salt"),
    170457: (None, PLAIN, "one raw vegetable"),
    746771: (None, FRESH, "one raw fruit"),
    168191: (None, PLAIN, "one fruit"),
    170287: ("cereals_containing_gluten", PLAIN, "bulgur is wheat; cooked in water"),
    174915: ("cereals_containing_gluten", None, "wheat bread; USDA does not list its ingredients"),
    174916: ("cereals_containing_gluten", None, "wheat bread; USDA does not list its ingredients"),
    170886: ("milk", None, "a milk product; its other ingredients and cultures are not listed"),
    2259796: ("milk", None, "cheese; its other ingredients are not listed"),
    170189: ("sesame", None, "sesame paste; its 115 mg sodium per 100 g shows that it can hold more than sesame"),
    171477: (None, None, "roasted meat; a marinade or an injected broth would not be listed (like the cooked chicken of the first 39)"),
}
#: a group that stays unknown although the food is one commodity: the record does not say whether it was treated
LEFT_UNKNOWN = {(168191, "sulphites"): "dried fruit is often treated with sulphites and the record does not say"}


def build():
    src = load_usda_candidate_sources()
    first = {int(r["food_ref"].split(":")[1]) for r in
             json.loads((ROOT / "data/phase3_drafts/food_reviews_draft.json").read_text(encoding="utf-8"))}
    added = {int(r["food_ref"].split(":")[1]) for name in ("sr_legacy", "foundation_additions") for r in
             json.loads((ROOT / f"data/phase3_drafts/food_reviews_draft_{name}.json").read_text(encoding="utf-8"))}
    assert set(FOODS) == added and not added & first, "every added food is classified once"
    ev = []
    for fid, (group, method, why) in sorted(FOODS.items()):
        rec = src[f"usda_fdc:{fid}"]
        source = (FOUNDATION if rec.source_release is None else SR_LEGACY).source_id
        common = dict(food_ref=rec.food_ref, source_id=source, recorded_by=BY, recorded_at=RECORDED)
        code = lambda g: f"AE-{fid}-{g.upper().replace('_', '-')}"                    # noqa: E731
        if group:
            ev.append(AllergenEvidence(evidence_id=f"{code(group)}-P", allergen=group, status="present", method_id=PRESENCE,
                                       reference=f"USDA description '{rec.name_en}': {why}", **common))
        for g in ALLERGEN_GROUPS if method else ():
            if g != group and (fid, g) not in LEFT_UNKNOWN:
                ev.append(AllergenEvidence(
                    evidence_id=f"{code(g)}-A", allergen=g, status="absent", method_id=method,
                    cross_contact="excluded" if method == FRESH else "not_assessed",
                    reference=f"USDA record '{rec.name_en}' documents one plain commodity: {why}"[:400], **common))
    used = {e.source_id for e in ev}
    es = AllergenEvidenceSet(
        evidence_set_id="gmp-allergen-evidence-additions", version="1.0.0", data_use="production", status="candidate",
        sources=tuple(s for s in (FOUNDATION, SR_LEGACY) if s.source_id in used), methods=tuple(METHODS), evidence=tuple(ev),
        notes=("CANDIDATE evidence prepared by the engineering team - nothing is approved and no professional reviewed it.",
               "The single-commodity method speaks of raw or dry commodities. The project lead decided on 2027-01-02 to use it for "
               "every record of one plain commodity, so also for pulses, rice and bulgur cooked in water, and for olive oil.",
               *(f"usda_fdc:{fid}, {g}: stays unknown; {why}." for (fid, g), why in LEFT_UNKNOWN.items()),
               "No statement means unknown, and unknown is never treated as absent."))
    problems = evidence_problems(es, {f"usda_fdc:{i}" for i in FOODS})
    assert not problems, problems
    return es


def main():
    es = build()
    OUT.write_text(json.dumps(json.loads(es.model_dump_json()), indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                   encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(es.evidence)} candidate statements, sha256 {es.sha256}")


if __name__ == "__main__":
    main()
