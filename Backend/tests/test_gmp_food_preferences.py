"""Food preferences in the GMP Backend: off by default, own data only, never a safety rule. SYNTHETIC foods and
patients; TEST DOUBLES for sign-in and the System Backend."""
from __future__ import annotations

import dataclasses
import json

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import backup, plan_store, preferences, preflight  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from app.store import SqliteStore, StoreError  # noqa: E402
from test_gmp_meal_plans import A, B, H, body, env, make_plan  # noqa: E402,F401

URL = "/gmp/food-preferences"


@pytest.fixture
def on(env, monkeypatch):                                                                             # noqa: F811
    monkeypatch.setenv(preferences.ENV, "on")
    return env


def put(env, uid=A, liked=(), disliked=()):                                                           # noqa: F811
    return env["client"].put(URL, json={"liked": [fx.ref(x) for x in liked], "disliked": [fx.ref(x) for x in disliked]},
                             headers=H(uid))


def foods(plan):
    return {i["food_ref"] for d in plan["days"] for s in d["slots"] for i in s["meal"]["items"]}


@pytest.mark.parametrize("value", [None, "", "off", "OFF"])
def test_off_by_default_nothing_is_offered_stored_or_used(env, monkeypatch, value):                   # noqa: F811
    monkeypatch.delenv(preferences.ENV, raising=False)
    if value is not None:
        monkeypatch.setenv(preferences.ENV, value)
    assert env["client"].get(URL, headers=H(A)).status_code == 404 and put(env, disliked=["FISH"]).status_code == 404
    assert env["store"].query(plan_store.PREFERENCES) == []
    env["store"].set(plan_store.PREFERENCES, A, {"patient_id": A, "liked": [], "disliked": [fx.ref("FISH")]})
    make_plan(env)                                                             # stored while it was on: not used now
    assert "food_preferences" not in env["store"].query(plan_store.SNAPSHOTS)[0]["bundle"]


def test_a_misspelt_switch_is_reported_and_never_means_on(env, monkeypatch):                           # noqa: F811
    monkeypatch.setenv(preferences.ENV, "yes")
    assert env["client"].get(URL, headers=H(A)).status_code == 503
    assert any(preferences.ENV in e for e in preflight.check({preferences.ENV: "yes"}, production=False)["errors"])
    assert not any(preferences.ENV in e for e in preflight.check({preferences.ENV: "on"}, production=False)["errors"])


def test_a_patient_reads_replaces_and_deletes_only_their_own(on):
    first = on["client"].get(URL, headers=H(A)).json()
    assert first["liked"] == first["disliked"] == [] and fx.ref("EGG") in {f["food_ref"] for f in first["foods"]}
    res = put(on, disliked=["FISH", "EGG", "FISH"], liked=["RICE"])
    assert res.status_code == 200
    assert (res.json()["liked"], res.json()["disliked"]) == ([fx.ref("RICE")], [fx.ref("EGG"), fx.ref("FISH")])
    assert on["client"].get(URL, headers=H(A)).json() == res.json()
    assert on["client"].get(URL, headers=H(B)).json()["disliked"] == []
    assert put(on, liked=["FISH"]).json()["disliked"] == []                                  # replaced, not merged
    assert put(on).status_code == 200 and on["store"].query(plan_store.PREFERENCES) == []    # cleared = deleted


def test_sign_in_is_required(on):
    assert on["client"].get(URL).status_code == 401 and on["client"].put(URL, json={}).status_code == 401


@pytest.mark.parametrize("sent", [
    {"liked": ["synthetic_test:NOWHERE"], "disliked": []}, {"liked": ["fish"], "disliked": []},
    {"liked": [fx.ref("EGG")], "disliked": [fx.ref("EGG")]}, {"liked": []},
    {"liked": [fx.ref("EGG")] * 101, "disliked": []}, {"liked": [], "disliked": [], "patient_id": B}])
def test_a_wrong_choice_is_refused_and_the_stored_one_stays(on, sent):
    put(on, disliked=["FISH"])
    assert on["client"].put(URL, json=sent, headers=H(A)).status_code == 422
    assert on["client"].get(URL, headers=H(A)).json()["disliked"] == [fx.ref("FISH")]


def test_what_the_patient_reads_can_be_saved_again_after_a_food_left_the_list(on):
    assert put(on, liked=["EGG"], disliked=["FISH", "RICE"]).status_code == 200
    engine = app.dependency_overrides[r.get_engine_config]()
    smaller = engine.catalogue.model_copy(update={"foods": {k: v for k, v in engine.catalogue.foods.items()
                                                            if k != fx.ref("FISH")}})
    app.dependency_overrides[r.get_engine_config] = lambda: dataclasses.replace(engine, catalogue=smaller)
    got = on["client"].get(URL, headers=H(A)).json()
    assert (got["liked"], got["disliked"]) == ([fx.ref("EGG")], [fx.ref("RICE")])
    assert {*got["liked"], *got["disliked"]} <= {f["food_ref"] for f in got["foods"]}
    again = on["client"].put(URL, json={k: got[k] for k in ("liked", "disliked")}, headers=H(A))
    assert again.status_code == 200 and again.json() == got


def test_without_a_released_catalogue_nothing_can_be_chosen(on):
    app.dependency_overrides[r.get_engine_config] = lambda: fx.EngineConfig("production", None, None, None)
    assert on["client"].get(URL, headers=H(A)).json()["foods"] == [] and put(on, liked=["EGG"]).status_code == 422


def test_the_plan_avoids_the_disliked_food_and_records_what_it_used(on):
    assert put(on, disliked=["EGG"]).status_code == 200
    assert fx.ref("EGG") in foods(make_plan(on, uid=B))
    mine = make_plan(on, rid="req-000002")
    # the fixture's variety rule needs every breakfast; an egg meal is used no more often than it must be
    eggs = sum(fx.ref("EGG") in {i["food_ref"] for i in s["meal"]["items"]} for d in mine["days"] for s in d["slots"])
    other = make_plan(on, uid=B, rid="req-000003")
    assert mine["validation"]["passed"]
    assert eggs < sum(fx.ref("EGG") in {i["food_ref"] for i in s["meal"]["items"]}
                      for d in other["days"] for s in d["slots"])
    snap = plan_store.latest_snapshot(on["store"], A)
    assert snap.bundle.food_preferences.disliked == (fx.ref("EGG"),)
    assert plan_store.latest_snapshot(on["store"], B).bundle.food_preferences is None


def test_preferences_delivered_with_the_patient_data_are_never_used(on):
    from dms_ml.meal_plan.contracts import FoodPreferences
    on["source"].bundles[A] = fx.bundle(A).model_copy(
        update={"food_preferences": FoodPreferences(disliked=(fx.ref("EGG"),))})
    make_plan(on)
    assert plan_store.latest_snapshot(on["store"], A).bundle.food_preferences is None


def test_changing_a_preference_does_not_undo_a_checked_replacement(on):
    plan = make_plan(on)
    base = f"/gmp/meal-plans/{plan['plan_id']}/replacements"
    offer = on["client"].post(f"{base}/options", json={"day_index": 2, "slot_id": "dinner"}, headers=H(A)).json()
    assert offer["alternatives"], offer
    assert put(on, disliked=["FISH"]).status_code == 200
    done = on["client"].post(base, json={"request_id": "swap-000001", "assessment_id":
                                         offer["alternatives"][0]["assessment_id"]}, headers=H(A))
    assert done.status_code == 201, done.text


@pytest.mark.parametrize("stored", [{"patient_id": B, "liked": [], "disliked": [fx.ref("EGG")]},
                                    {"patient_id": A, "liked": [], "disliked": ["not a food"]}, {"patient_id": A}])
def test_a_damaged_or_foreign_record_stops_the_request_instead_of_being_used(on, stored):
    on["store"].set(plan_store.PREFERENCES, A, stored)
    assert on["client"].get(URL, headers=H(A)).status_code == 503
    assert on["client"].post("/gmp/meal-plans", json=body(), headers=H(A)).status_code == 503
    assert put(on, liked=["RICE"]).status_code == 200                                 # the patient can replace it


def test_a_storage_failure_is_a_retry_and_no_plan_is_made(on, monkeypatch):
    def down(*a, **k):
        raise StoreError("down")
    monkeypatch.setattr(preferences, "load", down)
    monkeypatch.setattr(preferences, "save", down)
    assert on["client"].get(URL, headers=H(A)).status_code == 503 and put(on, liked=["EGG"]).status_code == 503
    assert on["client"].post("/gmp/meal-plans", json=body(), headers=H(A)).status_code == 503
    assert on["store"].query(plan_store.STATES) == []


def test_preferences_are_backed_up_and_older_backups_can_still_be_restored(on, tmp_path):
    make_plan(on)
    before = backup.export_lines(on["store"])
    head = json.loads(before[0])
    del head["collections"][plan_store.PREFERENCES]                             # as written before preferences existed
    assert backup.restore(SqliteStore(":memory:"), [json.dumps(head), *before[1:]])["conflicts"] == []
    put(on, disliked=["FISH"])
    lines = backup.export_lines(on["store"])
    target = SqliteStore(str(tmp_path / "restored.db"))
    backup.restore(target, lines)
    assert preferences.load(target, A) == preferences.load(on["store"], A) is not None
    on["store"].set(plan_store.PREFERENCES, B, {"patient_id": A, "liked": [], "disliked": []})       # under another id
    with pytest.raises(backup.BackupInvalid, match="not the id of its content"):
        backup.parse(backup.export_lines(on["store"]))
    head = json.loads(lines[0])
    del head["collections"][plan_store.PREFERENCES]                             # a document the header does not name
    with pytest.raises(backup.BackupInvalid, match="counts"):
        backup.parse([json.dumps(head), *lines[1:]])
