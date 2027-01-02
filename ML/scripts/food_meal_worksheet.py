#!/usr/bin/env python3
"""The review worksheet for the candidate foods and draft meals (Excel), its check, and its export for the release form.

    python scripts/food_meal_worksheet.py create <new file.xlsx>
    python scripts/food_meal_worksheet.py check  <filled file.xlsx>
    python scripts/food_meal_worksheet.py export <filled file.xlsx> <new file.json>

create  copies what the repository holds; everything that is a review starts empty and "not reviewed".
check   (exit 1 on a problem) finds changed data, and reviews without reviewer, role, date or evidence.
export  refuses a file with problems. It writes only APPROVED Arabic names and dietary restrictions, with their sources, as
        fields for data/release/gmp_release_settings_v1.json; a person copies them there. Allergens, quantities and the
        approval of foods and meals are counted, not exported: they change the evidence set and the meal definitions.

The tool approves nothing and cannot tell whether a reviewer is entitled to approve. Needs openpyxl:
python -m pip install "openpyxl==3.1.5" (not needed by the service or the engine).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from build_release import load_inputs  # noqa: E402
from dms_ml.meal_plan.catalogue_source_usda import usda_release  # noqa: E402
from dms_ml.meal_plan.contracts import ALLERGEN_CODES, DIETARY_RESTRICTIONS, NUTRIENT_KEYS  # noqa: E402
from dms_ml.meal_plan.withdrawn import WITHDRAWN_FOODS, withdrawn_meal  # noqa: E402

NOT_REVIEWED = "not reviewed"
STATUSES = (NOT_REVIEWED, "approved", "rejected", "change needed")
REVIEW = ("Approval status", "Reviewer name", "Reviewer role", "Review date", "Evidence or reference", "Comment")
SOURCE = ("Source ID", "Name", "Version", "Licence", "Supplied by")
NONE = "not reported"
NUTRIENT_NAMES = dict(zip(NUTRIENT_KEYS, ("Energy (kcal)", "Carbohydrate (g)", "Protein (g)", "Fat (g)", "Fibre (g)")))
ARABIC = re.compile("[\u0621-\u064a]")


@dataclass(frozen=True)
class Sheet:
    name: str
    data: tuple[str, ...]               # columns copied from the repository
    answers: dict                       # columns to fill in -> allowed values, or None for free text
    rows: list                          # the data columns of every row
    needed: tuple[str, ...] = ()        # answers without which a row cannot be approved

    @property
    def columns(self) -> tuple[str, ...]:
        return (*self.data, *self.answers, *REVIEW)


@cache
def sheets() -> list[Sheet]:
    foods, evidence, meals, _ = load_inputs()
    if set(NUTRIENT_NAMES) != set(NUTRIENT_KEYS):
        raise SystemExit("the nutrient list changed; update NUTRIENT_NAMES")
    name = {f.canonical_id: f.name_en for f in foods.foods}
    found = {}
    for e in evidence.evidence:
        found.setdefault((e.food_ref, e.allergen), []).append(e)

    def allergen(ref, group):
        entries = found.get((ref, group), [])
        if any(e.status == "present" for e in entries):
            return "present"
        return "may contain" if any(e.status == "may_contain" for e in entries) else "unknown"

    def value(x):
        return x.value if x.state == "reported" else NONE

    def nutrients_note(f):
        out = [f"{NUTRIENT_NAMES[k]}: {x.basis}" + (", needs acceptance" if x.needs_acceptance else "")
               for k, x in f.nutrients.items() if x.state == "reported"]
        return "; ".join(out)

    def source(f):
        u = usda_release(f.source_release)
        return f"USDA FoodData Central, {u.label}{f' ({u.note})' if u.note else ''}, record {f.source_record_id} ({f.source_category})"

    food_rows = [[f.canonical_id, f.name_en, source(f),
                  f.basis_amount, f.basis_unit, *(value(f.nutrients[k]) for k in NUTRIENT_KEYS), nutrients_note(f),
                  "; ".join(f"{p.description} = {p.gram_weight:g} g" for p in f.portions) or "none published",
                  ", ".join(a.replace("_", " ") for a in ALLERGEN_CODES if allergen(f.canonical_id, a) == "present") or "none recorded; not proof of absence",
                  WITHDRAWN_FOODS.get(f.canonical_id, "no")]
                 for f in foods.foods]
    allergen_rows = []
    for f in foods.foods:
        for a in ALLERGEN_CODES:
            stated = "; ".join(f"{e.status.replace('_', ' ')} (cross-contact: {e.cross_contact.replace('_', ' ')}; {e.reference}; method "
                               f"{e.method_id}, not approved)" for e in found.get((f.canonical_id, a), []))
            allergen_rows.append([f.canonical_id, f.name_en, a.replace("_", " "), allergen(f.canonical_id, a), stated or "no statement"])
    nutrients = {f.canonical_id: f.nutrients for f in foods.foods}
    meal_rows, amount_rows = [], []
    for d in meals:
        parts = []
        for x in d.components:
            draft = "PROPOSED DRAFT" in (x.quantity_source or "")
            amount_rows.append([d.template_id, d.name_en, x.food_ref, name[x.food_ref], x.quantity, x.unit,
                                "draft, to be confirmed" if draft else "from a USDA measure", x.quantity_source])
            parts.append(f"{name[x.food_ref]}: {x.quantity:g} {x.unit}" + (" (draft)" if draft else ""))
        totals = []
        for k in NUTRIENT_KEYS:
            exact = all(nutrients[x.food_ref][k].state == "reported" for x in d.components)
            totals.append(round(sum(nutrients[x.food_ref][k].value * x.quantity / 100 for x in d.components), 1) if exact else NONE)
        present = sorted({a.replace("_", " ") for x in d.components for a in ALLERGEN_CODES if allergen(x.food_ref, a) == "present"})
        meal_rows.append([d.template_id, d.name_en, ", ".join(d.meal_types), ", ".join(c.category.replace("_", " ") for c in d.categories),
                          "; ".join(parts), d.method_text or "none", *totals,
                          ", ".join(present) or "none recorded; not proof of absence", "; ".join(d.sources),
                          withdrawn_meal(d.template_id, (x.food_ref for x in d.components)) or "no"])
    if any(f.basis_amount != 100 or f.basis_unit != "g" for f in foods.foods) or any(x.unit != "g" for d in meals for x in d.components):
        raise SystemExit("a food is not stated per 100 g; the totals of this sheet would be wrong")
    return [
        Sheet("Foods", ("Food ID", "English name", "Food source", "Quantity", "Unit", *NUTRIENT_NAMES.values(), "How the values were obtained",
                        "Household measures", "Allergens present", "Withdrawn"), {}, food_rows),
        Sheet("Meals", ("Meal ID", "English name", "Meal type", "Proposed category", "Ingredients and quantities", "Preparation",
                        *NUTRIENT_NAMES.values(), "Allergens present", "Source", "Withdrawn"), {}, meal_rows),
        Sheet("Meal quantities", ("Meal ID", "Meal", "Food ID", "Food", "Quantity", "Unit", "Quantity status", "Quantity source"),
              {"Confirmed quantity (g)": None}, amount_rows, ("Confirmed quantity (g)",)),
        Sheet("Arabic names", ("ID", "Type", "English name"), {"Arabic name": None, "Source ID": None},
              [[f.canonical_id, "food", f.name_en] for f in foods.foods] + [[d.template_id, "meal", d.name_en] for d in meals],
              ("Arabic name", "Source ID")),
        Sheet("Restrictions", ("Food ID", "English name"),
              {**{r.replace("_", " "): ("compatible", "incompatible", "unknown") for r in DIETARY_RESTRICTIONS}, "Source ID": None},
              [[f.canonical_id, f.name_en] for f in foods.foods], (*(r.replace("_", " ") for r in DIETARY_RESTRICTIONS), "Source ID")),
        Sheet("Allergens", ("Food ID", "English name", "Allergen", "Status today", "Statements today"),
              {"Reviewed status": ("present", "may contain", "absent", "unknown"),
               "Cross-contact": ("excluded", "possible", "not assessed")}, allergen_rows, ("Reviewed status", "Cross-contact"))]


GUIDE = [
    ("GMP: review of the candidate foods and draft meals", "title"),
    ("Status: candidate data. Nothing in this file is approved, and no clinician or nutrition specialist has reviewed it.", "bold"),
    ("", ""), ("How to fill it in", "bold"),
    ("1. Change only the yellow cells. The white cells come from GMP's data; if one is wrong, write it under Comment.", ""),
    ("2. For each row choose an approval status. Then reviewer name, role, date and evidence are required.", ""),
    ("3. Leave a cell empty, or choose \"unknown\", when you do not know. GMP then does not use the food for the patients concerned.", ""),
    ("4. Arabic names and restrictions need a Source ID. Describe each source once in the sheet Sources.", ""),
    ("5. Different people may fill in different sheets.", ""),
    ("", ""), ("Sheets", "bold"),
    ("Foods: source, quantity, nutrition and known allergens of the 54 foods, for approval. 41 come from USDA Foundation, 13 from USDA SR Legacy, which was last released in 2018 and is not updated. The last 15 foods were added later. Fava beans are withdrawn: GMP does not offer them, even if they are approved here.", ""),
    ("Meals: ingredients, nutrition and known allergens of the 30 draft meals, for approval. The last 11 are local meals, added later. The meal with fava beans is withdrawn.", ""),
    ("Meal quantities: every ingredient of every meal. The amounts marked \"draft\" have no source yet.", ""),
    ("Arabic names: one name for each food and each meal.", ""),
    ("Restrictions: is the food compatible with a vegetarian, vegan, gluten-free or lactose-free diet?", ""),
    ("Allergens: one row for each food and each of the 14 allergen groups of Regulation (EU) No 1169/2011, Annex II.", ""),
    ("Sources: where names and restriction data come from, and why GMP may use them.", ""),
    ("", ""), ("Good to know", "bold"),
    ("\"not reported\" means that the source gives no value. It never means zero.", ""),
    ("\"unknown\" never means safe. A food with an unknown allergen is not offered to a patient with that allergy.", ""),
    ("Meal totals are calculated from the quantities shown. They change if you confirm another quantity.", ""),
    ("An approval here releases nothing. The project lead decides about the release separately.", ""),
    ("", ""), ("Example of a filled row, sheet Arabic names (invented, not a real food or person)", "bold"),
    ("Arabic name: مثال  |  Source ID: SRC-1  |  Approval status: approved  |  Reviewer name: Example Person  |  Reviewer role: "
     "translator  |  Review date: 2027-01-05  |  Evidence or reference: letter of 2027-01-05", "")]


def create(path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    side = Side(style="thin", color="BFBFBF")
    look = dict(border=Border(side, side, side, side), alignment=Alignment(wrap_text=True, vertical="top"))
    fill = PatternFill("solid", fgColor="FFFFCC")
    wide = {"English name": 34, "Meal": 34, "Food": 30, "Ingredients and quantities": 46, "Food source": 34, "How the values were obtained": 40,
            "Household measures": 30, "Preparation": 30, "Withdrawn": 30, "Source": 40, "Quantity source": 36, "Statements today": 50, "Allergens present": 26,
            "Evidence or reference": 30, "Comment": 30, "Arabic name": 30, "Food ID": 18, "ID": 18, "Meal ID": 16, "Name": 34, "Licence": 34}

    def fill_sheet(ws, columns, rows, answers):
        ws.append(columns)
        for row in rows:
            ws.append(row)
        ws.freeze_panes, ws.auto_filter.ref = "C2", f"A1:{get_column_letter(len(columns))}{len(rows) + 1}"
        ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
        ws.sheet_properties.pageSetUpPr.fitToPage, ws.print_title_rows = True, "1:1"
        for n, name in enumerate(columns, 1):
            letter = get_column_letter(n)
            ws.column_dimensions[letter].width = wide.get(name, 16)
            head = ws.cell(1, n)
            head.font, head.fill = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
            head.alignment = Alignment(wrap_text=True, vertical="center")
            for r in range(2, len(rows) + 2):
                cell = ws.cell(r, n)
                cell.font, cell.border, cell.alignment = Font(name="Arial", size=10), look["border"], look["alignment"]
                if name in answers:
                    cell.fill = fill
                if name == "Arabic name":
                    cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="right", readingOrder=2)
                if name == "Review date":
                    cell.number_format = "yyyy-mm-dd"
            if answers.get(name):
                rule = DataValidation(type="list", formula1='"' + ",".join(answers[name]) + '"', allow_blank=True, showErrorMessage=True)
                ws.add_data_validation(rule)
                rule.add(f"{letter}2:{letter}{len(rows) + 1}")

    book = Workbook()
    guide = book.active
    guide.title = "Read me"
    guide.column_dimensions["A"].width = 120
    for n, (text, kind) in enumerate(GUIDE, 1):
        cell = guide.cell(n, 1, text or None)
        cell.font = Font(name="Arial", size=14 if kind == "title" else 10, bold=bool(kind))
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    guide.sheet_view.showGridLines = False
    for s in sheets():
        blank = [None] * len(s.answers) + [NOT_REVIEWED] + [None] * (len(REVIEW) - 1)
        fill_sheet(book.create_sheet(s.name), s.columns, [r + blank for r in s.rows],
                   {**s.answers, **dict.fromkeys(REVIEW), "Approval status": STATUSES})
    fill_sheet(book.create_sheet("Sources"), SOURCE, [[f"SRC-{n}"] + [None] * 4 for n in range(1, 11)], dict.fromkeys(SOURCE[1:]))
    book.save(path)


def text(v) -> str:
    """A cell as text. Excel keeps 97.0 as 97 and 15 digits at most, so numbers are compared with 12."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v:.12g}"
    return "" if v is None else str(v).strip()


def read(path: Path) -> tuple[dict, list[str], dict]:
    """-> (sheet name -> rows as dicts, problems, sources that are complete)"""
    from openpyxl import load_workbook
    book = load_workbook(path, data_only=True)
    out, p = {}, []
    sources = {}
    if "Sources" not in book.sheetnames:
        return {}, ["the sheet Sources is missing"], {}
    for n, row in enumerate(book["Sources"].iter_rows(values_only=True), 1):
        if n == 1:
            if tuple(row[:len(SOURCE)]) != SOURCE:
                p.append("Sources: the columns were changed")
            continue
        got = dict(zip(SOURCE, map(text, row)))
        if any(got[k] for k in SOURCE[1:]):
            lacking = [k for k in SOURCE if not got[k]]
            if lacking or got["Source ID"] in sources:
                p.append(f"Sources row {n}: " + (f"{', '.join(lacking)} missing" if lacking else "the Source ID is used twice"))
            else:
                sources[got["Source ID"]] = got
    for s in sheets():
        if s.name not in book.sheetnames:
            p.append(f"the sheet {s.name} is missing")
            continue
        lines = [r for r in book[s.name].iter_rows(values_only=True) if any(v is not None for v in r)]
        if not lines or tuple(lines[0][:len(s.columns)]) != s.columns:
            p.append(f"{s.name}: the columns were changed")
            continue
        rows = [dict(zip(s.columns, r)) for r in lines[1:]]                          # sorting the rows is allowed
        key = lambda r: json.dumps([text(v) for v in r], ensure_ascii=False)         # noqa: E731
        if Counter(key([r[k] for k in s.data]) for r in rows) != Counter(key(r) for r in s.rows):
            p.append(f"{s.name}: white cells or rows differ from GMP's data")
        for r in rows:
            p += [f"{s.name}, {' / '.join(text(r[k]) for k in s.data[:3])}: {x}" for x in row_problems(s, r, sources)]
        out[s.name] = rows
    return out, p, sources


def row_problems(s: Sheet, r: dict, sources: dict) -> list[str]:
    status, p = text(r["Approval status"]), []
    if status not in STATUSES:
        return [f"approval status {status!r} is not one of {', '.join(STATUSES)}"]
    p += [f"{k}: {text(r[k])!r} is not one of {', '.join(v)}" for k, v in s.answers.items() if v and text(r[k]) and text(r[k]) not in v]
    if status == NOT_REVIEWED:
        return p
    p += [f"{status}, but {k} is missing" for k in ("Reviewer name", "Reviewer role", "Review date", "Evidence or reference") if not text(r[k])]
    day = r["Review date"]
    if text(day) and not isinstance(day, (date, datetime)) and not re.fullmatch(r"20\d\d-\d\d-\d\d", text(day)):
        p.append("the review date is not a date (YYYY-MM-DD)")
    if status != "approved":
        return p
    p += [f"approved, but {k} is missing" for k in s.needed if not text(r[k])]
    if text(r.get("Arabic name")) and not ARABIC.search(text(r["Arabic name"])):
        p.append("the Arabic name has no Arabic letters")
    if text(r.get("Source ID")) and text(r["Source ID"]) not in sources:
        p.append("the Source ID is not described in the sheet Sources")
    if (amount := r.get("Confirmed quantity (g)")) is not None and not (isinstance(amount, (int, float)) and amount > 0):
        p.append("the confirmed quantity is not a number above 0")
    return p


def fields(rows: dict, sources: dict) -> dict:
    """The approved names and restrictions, in the form of the release settings. An "unknown" is left out: it stays unknown."""
    approved = {k: [r for r in v if text(r["Approval status"]) == "approved"] for k, v in rows.items()}
    names = {text(r["ID"]): r for r in approved["Arabic names"]}
    diets = {}
    for r in approved["Restrictions"]:
        known = {d: text(r[d.replace("_", " ")]) for d in DIETARY_RESTRICTIONS if text(r[d.replace("_", " ")]) != "unknown"}
        if known:
            diets[text(r["Food ID"])] = (known, text(r["Source ID"]))
    named = {k: text(r["Source ID"]) for k, r in names.items()}
    used = set(named.values()) | {s for _, s in diets.values()}
    return {"sources": {i: {"name": s["Name"], "version": s["Version"], "licence": s["Licence"], "supplied_by": s["Supplied by"]}
                        for i, s in sources.items() if i in used},
            "arabic_names": {k: text(r["Arabic name"]) for k, r in names.items()}, "arabic_name_sources": named,
            "dietary_attributes": {k: v for k, (v, _) in diets.items()}, "dietary_attribute_sources": {k: s for k, (_, s) in diets.items()}}


def main(argv) -> int:
    if len(argv) not in (2, 3) or argv[0] not in ("create", "check", "export") or (len(argv) == 3) != (argv[0] == "export"):
        print(__doc__)
        return 2
    path = Path(argv[1])
    target = path if argv[0] == "create" else Path(argv[-1])
    if argv[0] != "check" and target.exists():
        print("the output file exists; nothing is overwritten")
        return 1
    if argv[0] == "create":
        create(path)
        print("written: " + ", ".join(f"{s.name} {len(s.rows)}" for s in sheets()) + " rows; nothing is approved")
        return 0
    try:
        rows, problems, sources = read(path)
    except Exception as exc:                                                          # a damaged file fails in many ways
        rows, problems, sources = {}, [f"the file cannot be read ({type(exc).__name__})"], {}
    for name, r in rows.items():
        print(f"{name}: {len(r)} rows, " + ", ".join(f"{n} {k}" for k, n in sorted(Counter(text(x["Approval status"]) for x in r).items())))
    if problems:
        print(f"{len(problems)} problem(s):", *(f"- {x}" for x in problems), sep="\n")
        return 1
    if argv[0] == "export":
        target.write_text(json.dumps(fields(rows, sources), indent=1, ensure_ascii=False), encoding="utf-8")
        print("written: approved names and restrictions. Copy the fields into the release form, then run build_release.py")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
