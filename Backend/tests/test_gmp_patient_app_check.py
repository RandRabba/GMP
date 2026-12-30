"""Patient_App/check_integration.py: files that DMS does not contain yet are never reported as merged, and the list of
these files hides nothing else. Small text files stand in for the two copies of the app."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[2] / "Patient_App"
NEW, CHANGED, SAME = "lib/gmp_new.dart", "lib/gmp_changed.dart", "lib/gmp_same.dart"


@pytest.fixture
def check(tmp_path, monkeypatch, capsys):
    """-> run(app files, list) = (passed, printed text) with GMP's three files in place"""
    spec = importlib.util.spec_from_file_location("check_integration", FOLDER / "check_integration.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    gmp = tmp_path / "gmp"
    write(gmp, {NEW: "new", CHANGED: "after", SAME: "same"})
    monkeypatch.setattr(module, "HERE", gmp)
    monkeypatch.setattr(module, "NOT_IN_DMS", gmp / "not_in_dms_yet.json")

    def run(app_files, new=(NEW,), changed=None):
        listed = {CHANGED: sha("before")} if changed is None else changed
        module.NOT_IN_DMS.write_text(json.dumps({"new": list(new), "changed": listed}), encoding="utf-8")
        app = tmp_path / f"app{len(list(tmp_path.iterdir()))}"
        write(app, app_files)
        return module.compare(app, module.gmp_files()), capsys.readouterr().out
    return run


def write(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(text.encode())


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def test_files_that_wait_for_the_merge_pass_and_are_named_as_not_in_dms(check):
    ok, said = check({CHANGED: "before", SAME: "same"})
    assert ok and "2 of 3 GMP files are NOT IN DMS yet" in said and f"new: {NEW}" in said and f"changed: {CHANGED}" in said
    assert "the other 1 GMP files match" in said and "all 3" not in said


@pytest.mark.parametrize("app_files, listed, said", [
    ({CHANGED: "before"}, {}, f"missing in the app: {SAME}"),
    ({CHANGED: "before", SAME: "other"}, {}, f"different: {SAME}"),
    ({CHANGED: "somebody else's change", SAME: "same"}, {}, f"different: {CHANGED}"),
    ({CHANGED: "before", SAME: "same", NEW: "another version"}, {}, f"different: {NEW}"),
    ({CHANGED: "before", SAME: "same", "lib/gmp_only_there.dart": ""}, {}, "only in the app: lib/gmp_only_there.dart"),
    ({CHANGED: "before", SAME: "same"}, {"new": ()}, f"missing in the app: {NEW}"),
    ({CHANGED: "before", SAME: "same"}, {"changed": {}}, f"different: {CHANGED}"),
    ({CHANGED: "before", SAME: "same"}, {"new": (NEW, "lib/gmp_gone.dart")}, "not a GMP file: lib/gmp_gone.dart")])
def test_every_difference_that_is_not_listed_exactly_still_fails(check, app_files, listed, said):
    ok, text = check(app_files, **listed)
    assert not ok and said in text


def test_after_the_merge_the_list_must_be_emptied(check):
    merged = {NEW: "new", CHANGED: "after", SAME: "same"}
    ok, text = check(merged)
    assert not ok and text.count("already in the app, remove it") == 2
    ok, text = check(merged, new=(), changed={})
    assert ok and "all 3 GMP files match the app" in text and "NOT IN DMS" not in text


def test_the_real_list_names_the_food_preferences_and_nothing_else():
    listed = json.loads((FOLDER / "not_in_dms_yet.json").read_text(encoding="utf-8"))
    assert listed["new"] == ["lib/gmp_food_preferences.dart", "lib/gmp_food_preferences_screen.dart",
                             "test/gmp_food_preferences_test.dart"]
    assert list(listed["changed"]) == ["lib/gmp_meal_plan_screen.dart"]
    assert all((FOLDER / name).is_file() for name in [*listed["new"], *listed["changed"]])
