#!/usr/bin/env python3
"""Build the pinned USDA SR LEGACY candidate source for GMP: a few selected foods that Foundation Foods does not cover.
Reproducible, offline.

    python scripts/build_usda_sr_legacy_source.py --zip <FoodData_Central_sr_legacy_food_csv_2018-04.zip> [--out <file>] [--drafts]

Reads the official USDA zip in place, refuses any other file (SHA-256 pin of build_usda_foundation_source.py) and writes
data/usda_sr_legacy/usda_fdc_sr_legacy_2018-04.source.json in the form of the Foundation source: EVERY published value of
each selected record with its unit and derivation code, as published. A value that USDA does not publish is absent; nothing
is computed, converted, averaged or filled in.

SR Legacy was released for the last time in April 2018 and is not updated. The selection below is an engineering choice of
records, not a review: no food is approved, and its allergens and diets are unknown. The exact description is checked, so a
wrong id cannot select another food.

--drafts also writes data/phase3_drafts/food_reviews_draft_sr_legacy.json (every review "imported", nothing decided). It
never overwrites that file, because it will hold the reviewers' work.
"""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_usda_foundation_source import PINS, SOURCE_DECISION, _rows, _sha, records  # noqa: E402

RELEASE = "2018-04"
OUT = ROOT / "data" / "usda_sr_legacy" / f"usda_fdc_sr_legacy_{RELEASE}.source.json"
DRAFTS = ROOT / "data" / "phase3_drafts" / "food_reviews_draft_sr_legacy.json"
ONLY = "the only record of this food in this state"
# FDC id -> (exact USDA description, why this record, what a reviewer must know)
SELECTED = {
    174915: ("Bread, pita, white, enriched",
             "two records differ only in enrichment (172816 is unenriched); all five engine values are the same. This is the record of "
             "the engineering demo",
             "ENRICHED with vitamins and iron; contains salt (sodium 536 mg per 100 g)"),
    174916: ("Bread, pita, whole-wheat", ONLY, "contains salt (sodium 421 mg per 100 g)"),
    171413: ("Oil, olive, salad or cooking", ONLY + "; the Foundation olive oils publish none of the five engine values",
             "the grade (extra virgin, refined) is not stated"),
    173753: ("Broadbeans (fava beans), mature seeds, cooked, boiled, without salt",
             "mature (dry) beans; 170378 is the immature green bean", ""),
    173757: ("Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked, boiled, without salt", ONLY, ""),
    172421: ("Lentils, mature seeds, cooked, boiled, without salt", ONLY, "the colour is not stated"),
    170287: ("Bulgur, cooked", ONLY, "the description does not say whether salt was added (sodium 5 mg per 100 g)"),
    169757: ("Rice, white, long-grain, regular, unenriched, cooked without salt",
             "the only cooked white rice whose description says 'without salt'", "long-grain, unenriched"),
    170886: ("Yogurt, plain, low fat", ONLY, "fat 1.55 g per 100 g"),
    171477: ("Chicken, broilers or fryers, breast, meat only, cooked, roasted", ONLY,
             "'meat only' = without skin; the description does not mention salt"),
    170189: ("Seeds, sesame butter, tahini, from roasted and toasted kernels (most common type)",
             "USDA itself calls it the most common of its four tahini records",
             "the description does not mention salt (sodium 115 mg per 100 g)"),
}


def decision(fdc: str) -> dict:
    _, why, note = SELECTED[int(fdc)]
    return {**SOURCE_DECISION, "source": "usda_fdc_sr_legacy",
            "rule": "second candidate source (GMP decision, 2027-01-02), only for a food that USDA Foundation Foods does not cover",
            "matching": "direct USDA SR Legacy record; no cross-source matching, fallback, averaging or substitution",
            "update_status": "SR Legacy was last released in April 2018 and is not updated",
            "record_choice": why, "reviewer_note": note or None}


def build(zip_path: Path) -> dict:
    if _sha(zip_path) != PINS["sr_legacy"]["sha256"]:
        raise SystemExit(f"{zip_path}: SHA-256 differs from the pinned USDA file (sr_legacy); nothing written")
    with zipfile.ZipFile(zip_path) as z:
        rows = {r["fdc_id"]: r for r in _rows(z, "sr_legacy_food.csv") if int(r["fdc_id"]) in SELECTED}
        derivation = {r["id"]: {"code": r["code"], "description": r["description"]} for r in _rows(z, "food_nutrient_derivation.csv")}
        if missing := sorted(SELECTED.keys() - {int(i) for i in rows}):
            raise SystemExit(f"not in the release: {missing}; nothing written")
        foods, unknown_ids = records(z, rows, "SR Legacy", derivation, decision)
    for f in foods:
        if f["description"] != SELECTED[f["fdc_id"]][0]:
            raise SystemExit(f"FDC id {f['fdc_id']} is {f['description']!r}, expected {SELECTED[f['fdc_id']][0]!r}; nothing written")
    return {
        "schema_version": "1.0.0", "source_id": "usda_fdc_sr_legacy", "release": RELEASE,
        "publisher": "U.S. Department of Agriculture, Agricultural Research Service (FoodData Central)",
        "licence": "CC0 1.0 Universal (public domain) - fdc.nal.usda.gov/api-guide (Licensing)",
        "citation": "U.S. Department of Agriculture, Agricultural Research Service. FoodData Central, SR Legacy (April 2018). "
                    "fdc.nal.usda.gov.",
        "update_status": "last released in April 2018; USDA does not update SR Legacy",
        "files": {"sr_legacy": PINS["sr_legacy"]}, "derivation_descriptions_from": "the same zip, food_nutrient_derivation.csv",
        "nutrient_ids_missing_from_nutrient_table": sorted(unknown_ids),
        "foods": foods}


def write_drafts() -> str:
    from dms_ml.meal_plan.catalogue_review import imported_review
    from dms_ml.meal_plan.catalogue_source_usda import load_usda_sr_legacy_source
    if DRAFTS.exists():
        return f"{DRAFTS.name} exists and was not changed"
    source = load_usda_sr_legacy_source()                       # only the pinned content
    reviews = [imported_review(source[ref], "production").model_dump(mode="json") for ref in sorted(source)]
    DRAFTS.write_text(json.dumps(reviews, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    return f"{DRAFTS.name}: {len(reviews)} reviews, nothing decided"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--drafts", action="store_true")
    a = ap.parse_args(argv)
    doc = build(a.zip)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    content = json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    print(f"{a.out.name}: {len(doc['foods'])} foods, content sha256 {hashlib.sha256(content.encode('utf-8')).hexdigest()}")
    if a.drafts:
        print(write_drafts())
    return 0


if __name__ == "__main__":
    sys.exit(main())
