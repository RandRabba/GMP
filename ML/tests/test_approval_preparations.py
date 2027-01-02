"""The tools and forms that prepare approvals: the feasibility experiment, the food and meal worksheet and the decision
form. All values here are invented; none of these tools may approve, release or recommend anything."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import food_meal_worksheet as ws  # noqa: E402
import plan_feasibility as pf  # noqa: E402
from dms_ml.meal_plan import catalogue, policy, templates  # noqa: E402
from dms_ml.meal_plan.contracts import ALLERGEN_CODES, NUTRIENT_KEYS  # noqa: E402

EXAMPLE = ROOT / "data/experiments/feasibility_example_v1.json"
REPORTS = ROOT.parent / "Audits_And_Reports"
WORKBOOK, FORM = REPORTS / "GMP_FOOD_AND_MEAL_REVIEW_WORKSHEET.xlsx", REPORTS / "GMP_OWNER_DECISION_FORM.md"


# ------------------------------------------------------------------------------------------------- feasibility
def small(**cases):
    x = {k: v for k, v in json.loads(EXAMPLE.read_text(encoding="utf-8")).items() if not k.startswith("_")}
    x["vary"] = {"portion.max_scale": [1.5, 3], "variety.max_uses_in_window": [7]}
    x["cases"].update({"energy_kcal": [1600, 2600], "carbohydrate_percent_of_energy": [45], "tolerance_percent": [20],
                       "meal_shares": x["cases"]["meal_shares"][:1], **cases})
    return x


def test_the_experiment_counts_every_case_and_is_marked_as_not_approved():
    result = pf.evaluate(small())
    low, high = result["rows"]
    assert [(r["successful"], r["unsuccessful"]) for r in (low, high)] == [(1, 1), (2, 0)]
    for row in result["rows"]:
        assert len(row["cases"]) == result["cases_per_row"] == 2
        assert all(bool(case["reasons"]) != case["plan"] for case in row["cases"])          # every failure has a reason
    text = pf.table(result)
    assert text.startswith("EXPERIMENTAL - NOT APPROVED") and "portion.max_scale = 1.5" in text and "1 / 2" in text
    assert "no recommendation" in result["notice"]


def test_the_same_experiment_gives_the_same_result_with_one_or_two_processes():
    assert pf.evaluate(small(), 1) == pf.evaluate(small(), 2)


def test_an_allergy_without_evidence_gives_no_plan_in_the_experiment_either():
    result = pf.evaluate(small(allergies=[["milk"]]))
    assert [r["successful"] for r in result["rows"]] == [0, 0]


def test_nothing_from_an_experiment_can_be_used_for_a_patient():
    for made in pf.inputs_for(small(), pf.variants(small())[0]):
        assert made.data_use == "synthetic_test"
    assert not catalogue.PRODUCTION_CATALOGUES and not templates.PRODUCTION_TEMPLATE_REGISTRIES and not policy.PRODUCTION_POLICIES


@pytest.mark.parametrize("change, said", [
    (lambda x: x.update(status="APPROVED"), "status must be"), (lambda x: x.pop("status"), "status is missing"),
    (lambda x: x["policy"].pop("medication_rule"), "medication_rule"),
    (lambda x: x["release"].update(alternative_energy=None), "alternative_energy is missing"),
    (lambda x: x["vary"].update({"portion.max_scale": [9]}), "policy values invalid"),
    (lambda x: x["vary"].update({"portion.scale_step": [0.2]}), "stated in policy and in vary"),
    (lambda x: x.update(approved_by="somebody"), "not a known field"),
    (lambda x: x["cases"].update(meal_shares=[{"breakfast": 0.4, "lunch": 0.4}]), "add up to 1"),
    (lambda x: x["cases"].update(energy_kcal=list(range(1000, 9000))), "at most")])
def test_an_incomplete_or_mislabelled_experiment_is_refused(tmp_path, capsys, change, said):
    x = small()
    change(x)
    path, out = tmp_path / "x.json", tmp_path / "out.json"
    path.write_text(json.dumps(x), encoding="utf-8")
    assert pf.main([str(path), "--out", str(out), "--processes", "1"]) == 1
    assert said in capsys.readouterr().out and not out.exists()


def test_the_result_file_is_new_and_never_among_the_librarys_data(tmp_path, capsys):
    path, out = tmp_path / "x.json", tmp_path / "out.json"
    path.write_text(json.dumps(small()), encoding="utf-8")
    assert pf.main([str(path), "--out", str(ROOT / "data/release/x.json"), "--processes", "1"]) == 1
    assert pf.main([str(path), "--out", str(out), "--processes", "1"]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["experiment"]["status"] == pf.STATUS
    assert pf.main([str(path), "--out", str(out), "--processes", "1"]) == 1
    capsys.readouterr()


# --------------------------------------------------------------------------------------------------- worksheet
def test_the_worksheet_has_every_food_and_meal_and_no_missing_value_became_zero():
    foods, evidence, meals, _ = ws.load_inputs()
    by = {s.name: s for s in ws.sheets()}
    assert {k: len(s.rows) for k, s in by.items()} == {"Foods": 54, "Meals": 34, "Meal quantities": 102, "Arabic names": 88,
                                                      "Restrictions": 54, "Allergens": 54 * len(ALLERGEN_CODES)}    # 39 + 15 and 19 + 15 added later
    first = by["Foods"].columns.index("Energy (kcal)")
    for food, row in zip(foods.foods, by["Foods"].rows):
        for k, shown in zip(NUTRIENT_KEYS, row[first:]):
            n = food.nutrients[k]
            assert shown == (n.value if n.state == "reported" else "not reported")
    present = {(e.food_ref, e.allergen.replace("_", " ")) for e in evidence.evidence if e.status == "present"}
    assert {(r[0], r[2]) for r in by["Allergens"].rows if r[3] == "present"} == present
    assert {r[3] for r in by["Allergens"].rows} == {"present", "unknown"}                # an unapproved "absent" stays unknown
    assert sum(r[6].startswith("draft") for r in by["Meal quantities"].rows) == 29 + 4 + 4 + 5
    shown_withdrawn = {r[0] for n in ("Foods", "Meals") for r in by[n].rows if r[by[n].columns.index("Withdrawn")] != "no"}
    assert shown_withdrawn == {"usda_fdc:173753", "MT-RCP-0105"}
    assert all(r[7].startswith("usda") for r in by["Meal quantities"].rows if not r[6].startswith("draft"))


def test_the_meal_totals_are_those_of_the_template_validation():
    known = {t["name_en"]: t for name in ("gmp_template_validation_v1", "gmp_template_validation_local_meals_v1")
             for t in json.loads((ROOT / f"data/candidate_templates/{name}.json").read_text(encoding="utf-8"))["templates"]}
    meals = next(s for s in ws.sheets() if s.name == "Meals")
    first = meals.columns.index("Energy (kcal)")
    assert len(known) == len(meals.rows) == 34
    for row in meals.rows:
        t = known[row[1]]
        for k, shown in zip(NUTRIENT_KEYS, row[first:]):
            assert (shown != "not reported") == t["reference_totals_complete"][k]
            assert shown == "not reported" or shown == pytest.approx(t["reference_totals"][k], abs=0.06)


@pytest.fixture(scope="module")
def empty(tmp_path_factory):
    pytest.importorskip("openpyxl", reason="openpyxl is needed only for the worksheet")
    path = tmp_path_factory.mktemp("worksheet") / "w.xlsx"
    assert ws.main(["create", str(path)]) == 0
    return path


@pytest.fixture
def book(empty, tmp_path):
    import openpyxl
    path = tmp_path / "w.xlsx"
    path.write_bytes(empty.read_bytes())

    def change(sheet=None, **cells):
        b = openpyxl.load_workbook(path)
        if sheet:
            page = b[sheet]
            heads = [c.value for c in page[1]]
            for name, value in cells.items():
                page.cell(2, heads.index(name.replace("_", " ")) + 1, value)
        b.save(path)
        return path
    return change


REVIEWED = {"Approval_status": "approved", "Reviewer_name": "Synthetic Person", "Reviewer_role": "test", "Review_date": "2026-12-30",
            "Evidence_or_reference": "synthetic"}


def source(book):
    return book("Sources", Name="Synthetic list", Version="1", Licence="test only", Supplied_by="test")


def test_the_empty_worksheet_is_valid_and_exports_nothing(book, tmp_path):
    out = tmp_path / "f.json"
    assert ws.main(["check", str(book())]) == 0 and ws.main(["export", str(book()), str(out)]) == 0
    assert not any(json.loads(out.read_text(encoding="utf-8")).values())
    assert ws.main(["export", str(book()), str(out)]) == 1 and ws.main(["create", str(book())]) == 1     # never overwritten


def test_only_approved_names_and_restrictions_are_exported_and_fit_the_release_form(book, tmp_path):
    source(book)
    book("Arabic names", Arabic_name="اسم تجريبي", Source_ID="SRC-1", **REVIEWED)
    path = book("Restrictions", vegetarian="compatible", vegan="unknown", gluten_free="incompatible", lactose_free="unknown",
                Source_ID="SRC-1", **REVIEWED)
    out = tmp_path / "f.json"
    assert ws.main(["export", str(path), str(out)]) == 0
    got = json.loads(out.read_text(encoding="utf-8"))
    ref = ws.sheets()[0].rows[0][0]
    assert got["arabic_names"] == {ref: "اسم تجريبي"} and got["dietary_attributes"] == {
        ref: {"vegetarian": "compatible", "gluten_free": "incompatible"}}                    # "unknown" is not stated
    form = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
    assert set(got) <= set(form)
    x = small()
    made = pf.build_release(
        pf.ReleaseSettings(release_id="experiment", version="0.0.0", released_by="experiment", released_at=pf.NOW, **x["release"], **got,
                           policy={**x["policy"], **pf.variants(x)[0]}), *ws.load_inputs())
    assert made.catalogue.foods[ref].name_ar == "اسم تجريبي"
    book("Arabic names", Approval_status="rejected")
    out2 = tmp_path / "g.json"
    assert ws.main(["export", str(path), str(out2)]) == 0 and not json.loads(out2.read_text(encoding="utf-8"))["arabic_names"]


@pytest.mark.parametrize("sheet, cells, said", [
    ("Foods", {"Approval_status": "approved"}, "Reviewer name is missing"),
    ("Foods", {"Approval_status": "yes"}, "is not one of"), ("Foods", {"English_name": "Another food"}, "differ from GMP's data"),
    ("Foods", {"Fibre_(g)": 0}, "differ from GMP's data"),
    ("Arabic names", {**REVIEWED, "Arabic_name": "Banana", "Source_ID": "SRC-1"}, "no Arabic letters"),
    ("Arabic names", {**REVIEWED, "Arabic_name": "اسم", "Source_ID": "SRC-9"}, "not described in the sheet Sources"),
    ("Restrictions", {**REVIEWED, "vegan": "compatible", "Source_ID": "SRC-1"}, "vegetarian is missing"),
    ("Allergens", {**REVIEWED, "Reviewed_status": "absent"}, "Cross-contact is missing"),
    ("Allergens", {**REVIEWED, "Reviewed_status": "safe", "Cross-contact": "excluded"}, "is not one of"),
    ("Meal quantities", {**REVIEWED, "Confirmed_quantity_(g)": -5}, "not a number above 0"),
    ("Meals", {**REVIEWED, "Review_date": "soon"}, "not a date"), ("Sources", {"Name": "Only a name"}, "Licence")])
def test_an_incomplete_review_or_changed_data_is_refused(book, tmp_path, capsys, sheet, cells, said):
    if sheet != "Sources":
        source(book)
    path, out = book(sheet, **cells), tmp_path / "f.json"
    assert ws.main(["check", str(path)]) == 1 and said in capsys.readouterr().out
    assert ws.main(["export", str(path), str(out)]) == 1 and not out.exists()


def test_the_worksheet_in_the_repository_is_current_and_nothing_in_it_is_approved():
    pytest.importorskip("openpyxl", reason="openpyxl is needed only for the worksheet")
    rows, problems, sources = ws.read(WORKBOOK)
    assert problems == [] and sources == {}
    assert {r["Approval status"] for page in rows.values() for r in page} == {"not reviewed"}


# ----------------------------------------------------------------------------------------------- decision form
def table_rows():
    return [[c.strip() for c in line.strip().strip("|").split("|")] for line in FORM.read_text(encoding="utf-8").splitlines()
            if re.match(r"\| (D\d|P\d\d|T\d\d|REL-\d|U-\d)", line)]


RECORDED = {"D5-2": ("Local dishes: still open", "Project lead", "2026-12-30"), "D8": ("(a) yes", "Project lead", "2026-12-30"),
            "D3-A": ("(a) yes", "Project lead", "2027-01-02"), "D3-R": ("Not supported in this version", "Project lead", "2027-01-02"),
            "P18": ("no", "Project lead", "2027-01-02")}


def test_the_decision_form_asks_for_every_blank_value_and_answers_only_the_recorded_decisions():
    asked = {m for row in table_rows() for m in re.findall(r"`([a-z_.]+)`", row[1])}
    release = json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))
    protocol = json.loads((ROOT / "data/release/gmp_target_protocol_settings_v1.json").read_text(encoding="utf-8"))
    blank = {k for k, v in release.items() if v is None} | {k for k, v in release["policy"].items() if v is None}
    targets = {k for k, v in protocol.items() if v is None}
    assert (len(blank), len(targets)) == (21, 13)
    assert asked == blank | targets | set(release["policy"])
    assert {f"D{n}" for n in range(3, 13)} <= {row[0].split("-")[0] for row in table_rows()}
    answered = {row[0]: row[-4:] for row in table_rows() if row[-4:] != [""] * 4}        # decision, person, date, evidence
    assert set(answered) == set(RECORDED)
    for code, (decision, person, day) in RECORDED.items():
        said = answered[code]
        assert decision in said[0] and (said[1], said[2]) == (person, day) and said[3]


def test_the_decision_form_shows_the_codes_and_present_values_of_the_real_files():
    items = {i["setting"]: i["item_id"] for i in json.loads(
        (ROOT / "data/candidate_policy/gmp_policy_proposal_v1.json").read_text(encoding="utf-8"))["items"]}
    filled = {k: v for k, v in json.loads((ROOT / "data/release/gmp_release_settings_v1.json").read_text(encoding="utf-8"))["policy"].items()
              if v is not None}
    shown = {re.search(r"`([a-z_.]+)`", row[1]).group(1): row for row in table_rows() if row[0].startswith("P")}
    assert {k: row[0] for k, row in shown.items()} == items
    for k, v in filled.items():
        assert shown[k][2] == ({True: "yes", False: "no"}[v] if isinstance(v, bool) else str(v))
