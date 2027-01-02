"""OPT-IN cross-backend scenarios A-H: data entered through the REAL DMS System Backend API, read by the REAL GMP app
through its REAL SystemBackendClient over HTTP, planned by the REAL engine, stored and read back. Run through
integration/run_dms_integration.py (skipped otherwise). SYNTHETIC patients, foods and settings only.

What is NOT real (everything else is the code of the two backends):
  Firebase tokens and Firestore of the System Backend   its repository's own test doubles (integration/dms_test_server.py)
  meal recognition and USDA FoodData Central            fakes behind the real clients: no network (scenario_data.py)
  GMP's Firebase check                                  ItVerifier (the same test tokens on both sides)
  the released catalogue / templates / policy           a SYNTHETIC release of the candidate data, registered in this
                                                        process only. The production registries are EMPTY: without this,
                                                        every plan is refused (test_a4).
  who classifies a glucose reading                      this test posts the event (the System Backend does not send it)
GMP storage: SQLite, or a local Firestore emulator when FIRESTORE_EMULATOR_HOST is set.
The phone app and the doctor page are not started here: this is backend / API testing, not user-interface testing.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time
import uuid
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

URL = os.environ.get("DMS_INTEGRATION_URL")
pytestmark = pytest.mark.skipif(not URL, reason="run through integration/run_dms_integration.py (DMS_INTEGRATION_URL)")
if URL:
    pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

GMP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GMP_DIR / "integration"))
import scenario_data  # noqa: E402
import synthetic_release  # noqa: E402

from app.gmp.meal_plans import backup, plan_store, service_auth  # noqa: E402
from app.gmp.meal_plans.data_source import SystemBackendClient  # noqa: E402
from app.gmp.meal_plans.identity import VerifiedIdentity  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from app.store import StoreError, get_store  # noqa: E402
from test_gmp_dms_integration import H, ItVerifier  # noqa: E402

TZ = "Asia/Bahrain"
EGGS, BANANA, APPLE = "usda_fdc:748967", "usda_fdc:1105314", "usda_fdc:1750341"
BREAD, WALNUTS, DRAGONFRUIT = "usda_fdc:2758994", "usda_fdc:2346394", "usda_fdc:9000001"
SALMON = "usda_fdc:2684440"
TARGETS = scenario_data.TARGETS
SWAP = {"rule_id": "SUB-SYN-WALNUT-BREAD", "from_food_ref": WALNUTS, "to_food_ref": BREAD,       # SYNTHETIC rule
        "amount_ratio": 1.2, "meal_types": ("breakfast",)}
# SYNTHETIC rules for a food the patient must not eat. Nobody has confirmed that this bread is free of tree nuts.
TO_BREAD = {**SWAP, "uses": ("allergen",)}
TO_BANANA = {**TO_BREAD, "rule_id": "SUB-SYN-WALNUT-FRUIT", "to_food_ref": BANANA, "amount_ratio": 3.0}
# SYNTHETIC: who may eat what is not reviewed for any food. Cheddar and mozzarella are left out on purpose: unknown.
VEGETARIAN = {f"usda_fdc:{n}": {"vegetarian": v} for v, ids in {
    "compatible": (748967, 2758994, 321360, 2346396, 746772, 1105314, 330137, 325430, 323294, 328841, 2346406, 2644283,
                   2512381, 790646, 2644288, 1750341, 2346409, 746773, 2346394, 746770, 2262072),
    "incompatible": (331960, 334194, 746785, 333374, 2684440)}.items() for n in ids}
PLAN_COLLECTIONS = ("STATES", "HEADERS", "DAYS")


# -------------------------------------------------------------------------------------------------- GMP side
@pytest.fixture(scope="module")
def releases(tmp_path_factory):
    return {"wide": synthetic_release.release_files(tmp_path_factory.mktemp("wide"), dietary_attributes=VEGETARIAN,
                                                    **{"variety.max_uses_in_window": 7}),
            "keeps_meals": synthetic_release.release_files(tmp_path_factory.mktemp("keeps"), **{
                "preservation.enabled": True, "preservation.accept_estimated_portions": True,
                "preservation.max_history_meals_per_type": 3}),
            "measured_only": synthetic_release.release_files(tmp_path_factory.mktemp("measured"), **{
                "preservation.enabled": True, "preservation.accept_estimated_portions": False,
                "preservation.max_history_meals_per_type": 3}),
            "keeps_meals_often": synthetic_release.release_files(tmp_path_factory.mktemp("often"), **{
                "variety.max_uses_in_window": 7, "preservation.enabled": True,
                "preservation.accept_estimated_portions": True, "preservation.max_history_meals_per_type": 3}),
            "exchanges_unsuitable": synthetic_release.release_files(
                tmp_path_factory.mktemp("exchange"), [TO_BREAD, TO_BANANA], **{
                    "variety.max_uses_in_window": 7, "preservation.enabled": True,
                    "preservation.accept_estimated_portions": True, "preservation.max_history_meals_per_type": 3}),
            "with_substitution": synthetic_release.release_files(tmp_path_factory.mktemp("substitution"), [SWAP], **{
                "preservation.enabled": True, "preservation.accept_estimated_portions": True,
                "preservation.max_history_meals_per_type": 3})}


@pytest.fixture
def store(tmp_path):
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        from test_gmp_meal_plans_firestore import _clear, emulator_store
        _clear()
        s = emulator_store().with_operation_timeout(plan_store.DEFAULT_GMP_TIMEOUT_SECONDS)
    else:
        from app.store import SqliteStore
        s = SqliteStore(str(tmp_path / "gmp.db"))
    app.dependency_overrides[get_store] = lambda: s
    yield s
    app.dependency_overrides.clear()


class Gmp:
    """The real GMP app with its production engine loader; ``use(release)`` pins and registers a release."""

    def __init__(self, store, monkeypatch, releases):
        self.setenv = monkeypatch.setenv
        self.store, self._mp, self._releases, self.ahead = store, monkeypatch, releases, timedelta(0)
        self.source = SystemBackendClient(URL)
        self.http = TestClient(app, raise_server_exceptions=False)
        app.dependency_overrides.update({
            r.get_token_verifier: lambda: ItVerifier(), r.get_data_source: lambda: self.source,
            r.get_doctor_authority: lambda: self.source,          # in production: the same System Backend client
            r.get_clock: lambda: (lambda: datetime.now(timezone.utc) + self.ahead)})

    def use(self, name):
        synthetic_release.register(self._releases[name], self._mp.setenv, self._mp.setitem)
        self.catalogue = self._releases[name]["CATALOGUE"][1]
        return self

    def withdraw_release(self):
        for key in ("CATALOGUE", "TEMPLATE_REGISTRY", "POLICY"):
            self._mp.delenv(f"DMS_GMP_{key}_PATH")
            self._mp.delenv(f"DMS_GMP_{key}_SHA256")

    def get(self, path, uid):
        return self.http.get(f"/gmp{path}", headers=H(f"it-{uid}"))

    def post(self, path, uid, body):
        return self.http.post(f"/gmp{path}", json=body, headers=H(f"it-{uid}"))

    def request(self, uid, rid=None, **over):
        return self.post("/meal-plans", uid, {
            "request_id": rid or f"xb-{uuid.uuid4().hex}", "duration_days": 7,
            "start_date": datetime.now(ZoneInfo(TZ)).date().isoformat(), "time_zone": TZ, **over})

    def plan(self, uid, **over):
        res = self.request(uid, **over)
        assert res.status_code == 201, res.text
        plan = res.json()["plan"]
        assert plan["patient_id"] == uid and plan["validation"]["passed"]
        return plan

    def refused(self, uid, **over):
        """A refusal with reasons, and nothing an app could show as a plan."""
        before = self.history(uid)
        res = self.request(uid, **over)
        assert res.status_code == 200 and res.json()["status"] == "refused", res.text
        assert "plan" not in res.json() and self.history(uid) == before
        return res.json()["refusal"]

    def active(self, uid):
        res = self.get("/meal-plans/active", uid)
        return res.json()["plan"] if res.status_code == 200 else None

    def history(self, uid):
        return self.get("/meal-plans/history", uid).json()["versions"]

    def state(self, uid):
        return plan_store.load_state(self.store, uid)

    def event(self, uid, classification="critical", event_id=None):
        """An authoritative classification as the System Backend would send it (it does not send any yet)."""
        self.ahead += timedelta(minutes=1)
        event_id = event_id or f"ev-{uuid.uuid4().hex}"
        measured = datetime.now(timezone.utc) + self.ahead - timedelta(seconds=10)
        return self.http.post("/gmp/internal/glucose-events", json={
            "event": {"event_id": event_id, "patient_id": uid, "reading_id": f"rd-{event_id}",
                      "measured_at": measured.isoformat(), "classification": classification,
                      "classification_source": "SYNTHETIC classifier"},
            "bundle": bundle(uid).model_dump(mode="json")},
            headers={"X-DMS-Service-Assertion": service_auth.encode_assertion(
                issuer=service_auth.SYSTEM, audience=service_auth.GMP, subject=uid, purpose="gmp.glucose_event")})

    def put_on_hold(self, uid):
        assert [self.event(uid).json()["action"] for _ in range(2)] == ["episode_opened", "hold_set"]
        assert self.state(uid).active_hold is not None


@pytest.fixture
def gmp(store, monkeypatch, releases):
    return Gmp(store, monkeypatch, releases).use("keeps_meals")


# ----------------------------------------------------------------------------------------- System Backend side
def dms(method, path, uid, **kw):
    headers = {} if uid is None else H(f"it-{uid}")
    return httpx.request(method, f"{URL}/api/v1{path}", headers={**headers, **kw.pop("headers", {})}, timeout=20, **kw)


def ok(res, code=200):
    assert res.status_code == code, (res.status_code, res.text)
    return res.json()


def bundle(uid):
    """What GMP's real client receives and accepts for this patient."""
    return SystemBackendClient(URL).fetch_bundle(VerifiedIdentity(uid=uid, token=f"it-{uid}"))


_used = {}


def new_patient(kind="x-std"):
    _used[kind] = _used.get(kind, 0) + 1
    assert _used[kind] <= scenario_data.POOLS[kind], f"add patients to scenario_data.POOLS[{kind!r}]"
    return f"{kind}-{_used[kind]:02d}"


def put_info(uid, section, body, *, reviewed=True):
    """The patient enters a section; the linked doctor reviews that version (the System Backend's existing step)."""
    record = ok(dms("PUT", f"/me/patient-info/{section}", uid, json=body))
    if reviewed:
        ok(dms("POST", f"/patients/{scenario_data.seq_of(uid)}/patient-info/{section}/review", "doc1",
               json={"supplied_at": record["supplied_at"]}))
    return record


def put_targets(uid, *, snack=True, **extra_slots):
    body = {**TARGETS, "effective_from": (datetime.now(ZoneInfo(TZ)).date() - timedelta(days=2)).isoformat(),
            "per_slot": {k: v for k, v in TARGETS["per_slot"].items() if snack or k != "snack_1"} | extra_slots}
    base = f"/patients/{scenario_data.seq_of(uid)}/nutrition-targets"
    created = ok(dms("POST", base, "doc1", json=body), 201)
    return ok(dms("POST", f"{base}/{created['id']}/submit", "doc1"))


def allergic_to(*codes):
    return {"allergens": [{"code": c} for c in codes]} if codes else {"confirmed_none": True}


def ready_patient(*allergens, kind="x-std", snack=True, reviewed=True, targets=True, body=(170.0, 75.5), **extra_slots):
    """A patient whose information was entered completely through the System Backend's API."""
    uid = new_patient(kind)
    put_info(uid, "allergies", allergic_to(*allergens), reviewed=reviewed)
    put_info(uid, "dietary-restrictions", {"confirmed_none": True}, reviewed=reviewed)
    ok(dms("PUT", "/me/patient-info/sex", uid, json={"value": "female"}))
    today = datetime.now(timezone.utc).date().isoformat()
    for k, v, unit in zip(("height", "weight"), body, ("cm", "kg")):
        ok(dms("POST", "/me/patient-info/measurements", uid,
               json={"kind": k, "value": v, "unit": unit, "measured_on": today}), 201)
    if targets:
        put_targets(uid, snack=snack, **extra_slots)
    return uid


def add_safe_meals(uid):
    """Confirmed meals of single foods only. With an allergy, the synthetic release alone has too few verified meals."""
    for p in ("salmon_rice", "eggs_rice"):
        confirmed_meal(uid, p, "lunch")
    return {confirmed_meal(uid, p, "breakfast") for p in ("eggs_banana", "eggs_apple")}


def _png(colour):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    raw = (b"\0" + bytes(colour) * 64) * 64
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def upload(uid, photo, rid=None):
    rid = rid or f"photo-{uuid.uuid4().hex}"
    res = dms("POST", f"/meals/analyses?clientRequestId={rid}", uid, content=_png(scenario_data.PHOTOS[photo][0]),
              headers={"Content-Type": "image/png"})
    return rid, res


def confirm(uid, rid, meal_type, *, hours_ago=5, **over):
    eaten = datetime.now(timezone.utc) - timedelta(hours=hours_ago)
    return dms("PUT", f"/meals/analyses/{rid}/confirmation", uid,
               json={"meal_type": meal_type, "eaten_at": eaten.isoformat(), **over})


def confirmed_meal(uid, photo, meal_type, **over):
    rid, res = upload(uid, photo)
    assert ok(res, 201)["status"] == "pending_review"
    assert ok(confirm(uid, rid, meal_type, **over))["status"] == "confirmed"
    return rid


# ------------------------------------------------------------------------------------------------ plan helpers
def slots(plan, slot_id=None):
    return [s for d in plan["days"] for s in d["slots"] if slot_id in (None, s["slot_id"])]


def foods(plan):
    return {i["food_ref"] for s in slots(plan) for i in s["meal"]["items"]}


def from_meal(plan, rid):
    return [s for s in slots(plan) if (s["meal"].get("source_meal") or {}).get("meal_record_id") == rid]


def reason_codes(refusal):
    return [x["code"] for x in refusal["reasons"]]


# =========================================================================================== A: confirmed meals
def test_a1_a_confirmed_meal_travels_from_the_photo_to_the_stored_plan(gmp):
    uid, other = ready_patient(), ready_patient()
    rid, res = upload(uid, "eggs_banana")
    assert ok(res, 201)["status"] == "pending_review"
    assert bundle(uid).confirmed_meals.items == ()                       # an unconfirmed analysis is not a meal
    assert not from_meal(gmp.plan(uid), rid)

    ok(confirm(uid, rid, "breakfast"))
    (meal,) = bundle(uid).confirmed_meals.items
    assert (meal.meal_record_id, meal.revision, meal.meal_type) == (rid, 1, "breakfast")
    assert [(i.food_ref, i.amount, i.unit, i.portion_source) for i in meal.items] == \
        [(EGGS, 100.0, "g", "ai_visual_estimate"), (BANANA, 150.0, "g", "ai_visual_estimate")]
    assert bundle(other).confirmed_meals.items == ()                     # it belongs to this patient only

    plan = gmp.plan(uid)
    kept = from_meal(plan, rid)
    assert kept and {s["slot_id"] for s in kept} == {"breakfast"}
    for s in kept:
        assert s["meal"]["origin"] == "preserved" and s["meal"].get("template") is None
        assert [(i["food_ref"], i["amount"]) for i in s["meal"]["items"]] == [(EGGS, 100.0), (BANANA, 150.0)]
    assert foods(plan) <= set(gmp.catalogue.foods)
    # stored and read back unchanged, by its owner only
    assert gmp.active(uid) == plan == ok(gmp.get(f"/meal-plans/{plan['plan_id']}", uid))["plan"]
    assert [v["status"] for v in gmp.history(uid)] == ["active", "superseded"]
    assert gmp.get(f"/meal-plans/{plan['plan_id']}", other).status_code == 404 and gmp.active(other) is None
    assert not from_meal(gmp.plan(other), rid)

    ok(dms("POST", f"/meals/analyses/{rid}/discard", uid))               # discarded: gone from the next plan
    assert bundle(uid).confirmed_meals.items == ()
    assert not from_meal(gmp.plan(uid), rid)


def test_a2_only_the_owner_can_confirm_or_read_a_meal(gmp):
    uid, other = new_patient(), new_patient()
    rid, res = upload(uid, "apple")
    ok(res, 201)
    for who, code in ((other, 404), ("doc1", 403), ("doc2", 403), ("care1", 403), (None, 401)):
        assert confirm(who, rid, "snack").status_code == code, who
        assert dms("GET", f"/meals/analyses/{rid}", who).status_code == code, who
    assert ok(dms("GET", f"/meals/analyses/{rid}", uid))["status"] == "pending_review"
    assert bundle(uid).confirmed_meals.items == () == bundle(other).confirmed_meals.items


def test_a3_a_corrected_meal_replaces_the_earlier_version_and_a_change_is_recorded(gmp):
    uid = ready_patient()
    rid = confirmed_meal(uid, "eggs_big_banana", "breakfast")            # too much carbohydrate for the breakfast slot
    kept = from_meal(gmp.plan(uid), rid)
    assert kept
    for s in kept:                                                      # one smaller portion, recorded as a change
        assert s["meal"]["origin"] == "modified" and s["meal"]["change"]["kind"] == "portion_adjustment"
        assert s["meal"]["change"]["fixes"] and set(s["meal"]["target_check"].values()) <= {"within", "not_targeted"}
    assert [i.amount for i in bundle(uid).confirmed_meals.items[0].items] == [100.0, 350.0]      # history untouched

    ok(confirm(uid, rid, "breakfast", components=[
        {"action": "correct", "component_id": "c2", "portion_amount": 160, "portion_unit": "g"}]))
    (meal,) = bundle(uid).confirmed_meals.items
    assert meal.revision == 2 and (meal.items[1].amount, meal.items[1].portion_source) == (160.0, "user_entered")
    kept = from_meal(gmp.plan(uid), rid)
    assert kept and all(s["meal"]["origin"] == "preserved" and s["meal"]["source_meal"]["revision"] == 2 for s in kept)


def test_a4_without_released_production_data_nothing_is_planned(gmp):
    uid = ready_patient()
    rid = confirmed_meal(uid, "eggs_banana", "breakfast")
    gmp.withdraw_release()                                               # as in the repository today: nothing released
    assert ok(gmp.http.get("/gmp/health"))["production_inputs_ready"] is False
    assert "policy_not_approved" in reason_codes(gmp.refused(uid))
    assert gmp.active(uid) is None and gmp.history(uid) == []
    assert bundle(uid).confirmed_meals.items[0].meal_record_id == rid    # the patient's meal is not affected


def test_a5_released_files_that_are_not_registered_are_not_used(gmp, monkeypatch):
    from dms_ml.meal_plan import catalogue
    uid = ready_patient()
    monkeypatch.delitem(catalogue.PRODUCTION_CATALOGUES, gmp.catalogue.catalogue_id)
    assert gmp.refused(uid)["reasons"] and gmp.history(uid) == []


def test_a6_invalid_or_incomplete_meals_never_reach_a_plan(gmp):
    uid = ready_patient()
    rid, res = upload(uid, "eggs_banana")
    ok(res, 201)
    assert confirm(uid, rid, "breakfast", hours_ago=-24).status_code == 422                      # in the future
    assert confirm(uid, rid, "breakfast", hours_ago=31 * 24).status_code == 422                  # too old
    assert confirm(uid, rid, "brunch").status_code == 422                                        # no such meal type
    assert confirm(uid, rid, "breakfast", components=[{"action": "keep", "component_id": "c9"}]).status_code == 422
    assert confirm(uid, rid, "breakfast", components=[{"action": "remove", "component_id": c}
                                                      for c in ("c1", "c2")]).status_code == 422  # nothing left
    assert confirm(uid, "photo-that-never-existed", "breakfast").status_code == 404
    assert bundle(uid).confirmed_meals.items == ()

    unknown = confirmed_meal(uid, "unknown_dish", "breakfast")           # the patient confirms a food nobody can match
    mixed = confirmed_meal(uid, "eggs_banana", "breakfast", components=[
        {"action": "add", "food_identity": "mystery sauce", "portion_amount": 30, "portion_unit": "g"}])
    assert bundle(uid).confirmed_meals.items == ()                       # left out whole, never sent in part
    plan = gmp.plan(uid)
    assert not from_meal(plan, unknown) and not from_meal(plan, mixed)
    ok(dms("POST", f"/meals/analyses/{rid}/discard", uid))
    assert confirm(uid, rid, "breakfast").status_code == 409             # a discarded analysis stays discarded


def test_a7_estimated_portions_are_kept_only_when_the_policy_accepts_them(gmp):
    uid = ready_patient()
    rid = confirmed_meal(uid, "eggs_banana", "breakfast")
    plan = gmp.use("measured_only").plan(uid)
    assert not from_meal(plan, rid) and all(s["meal"]["origin"] == "new" for s in slots(plan))


def test_a8_an_ingredient_is_replaced_only_under_an_approved_rule(gmp):
    """The third step for a patient's own meal: keep -> one portion change -> ONE approved substitution. The rule here
    is SYNTHETIC; no substitution rule has been approved for the project."""
    uid = ready_patient()
    rid = confirmed_meal(uid, "eggs_walnuts", "breakfast")               # too little carbohydrate at any portion size
    assert not from_meal(gmp.plan(uid), rid)                             # no rule: the meal is not used, not altered
    plan = gmp.use("with_substitution").plan(uid)
    kept = from_meal(plan, rid)
    assert kept and {s["slot_id"] for s in kept} == {"breakfast"}
    for s in kept:
        change = s["meal"]["change"]
        assert s["meal"]["origin"] == "modified" and change["kind"] == "ingredient_substitution"
        assert (change["from_food_ref"], change["to_food_ref"]) == (WALNUTS, BREAD)
        assert (change["from_amount"], change["to_amount"]) == (50.0, 60.0)
        assert change["substitution_rule_id"] == SWAP["rule_id"] and change["fixes"]
        assert [(i["food_ref"], i["amount"]) for i in s["meal"]["items"]] == [(EGGS, 100.0), (BREAD, 60.0)]
        assert set(s["meal"]["target_check"].values()) <= {"within", "not_targeted"}
    assert from_meal(gmp.active(uid), rid) == kept
    assert [i.food_ref for i in bundle(uid).confirmed_meals.items[0].items] == [EGGS, WALNUTS]   # history untouched


def test_a9_a_food_with_the_patients_allergen_is_exchanged_only_under_a_rule_for_that_case(gmp):
    """The unsafe case, across both backends: the allergy and the meal come from the patient's DMS record. SYNTHETIC
    rule. Whether GMP may do this at all is an open decision; without such a rule the meal is not used."""
    uid = ready_patient("tree_nuts", snack=False)
    for p in ("salmon_rice", "eggs_rice"):
        confirmed_meal(uid, p, "lunch")
    rid = confirmed_meal(uid, "eggs_walnuts", "breakfast")                # the only possible breakfast of this patient
    refusal = gmp.use("keeps_meals_often").refused(uid)                   # no rule: the meal is dropped, not altered
    assert "confirmed_meal_contains_patient_allergen" in {e["reason_code"] for e in refusal["exclusions_summary"]}
    plan = gmp.use("exchanges_unsuitable").plan(uid)
    kept = from_meal(plan, rid)
    assert kept and WALNUTS not in plan["foods"]
    for s in kept:
        change = s["meal"]["change"]
        # the bread rule comes first, but this bread is not confirmed free of tree nuts for the patient
        assert (change["from_food_ref"], change["to_food_ref"]) == (WALNUTS, BANANA)
        assert change["substitution_rule_id"] == TO_BANANA["rule_id"]
        assert "food:contains_patient_allergen" in change["fixes"]
        assert set(s["meal"]["target_check"].values()) <= {"within", "not_targeted"}
    assert_only_verified_foods(gmp, plan, "tree_nuts")
    assert from_meal(gmp.active(uid), rid) == kept


def test_a10_food_preferences_kept_by_gmp_order_the_meals_and_never_beat_the_allergy(gmp, monkeypatch):
    """Preferences are GMP's own data (DMS has no such field) and are off unless switched on (open decision D8)."""
    uid = ready_patient(snack=False)
    assert gmp.get("/food-preferences", uid).status_code == 404
    monkeypatch.setenv("DMS_GMP_FOOD_PREFERENCES", "on")
    def salmon(plan):
        return sum(i["food_ref"] == SALMON for s in slots(plan) for i in s["meal"]["items"])
    def prefer(who, **choice):
        res = gmp.http.put("/gmp/food-preferences", json={"liked": [], "disliked": [], **choice}, headers=H(f"it-{who}"))
        assert res.status_code == 200, res.text
    prefer(uid, liked=[SALMON])
    assert salmon(gmp.plan(uid)) > 0
    prefer(uid, disliked=[SALMON])
    assert salmon(gmp.plan(uid)) == 0
    allergic = ready_patient("fish", snack=False)
    add_safe_meals(allergic)
    prefer(allergic, liked=[SALMON])
    plan = gmp.use("keeps_meals_often").plan(allergic)
    assert salmon(plan) == 0 and SALMON not in plan["foods"]              # named only in the list of excluded foods
    assert_only_verified_foods(gmp, plan, "fish")


# =================================================================================================== B: snacks
def test_b1_a_snack_slot_is_planned_within_its_targets_and_read_back(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    snacks = slots(plan, "snack_1")
    assert len(snacks) == 7 and all(len(d["slots"]) == 4 for d in plan["days"])
    templates = {t.template_id: t for t in gmp._releases["keeps_meals"]["TEMPLATE_REGISTRY"][1].templates}
    for s in snacks:
        assert s["meal_type"] == "snack" and s["category"] == "morning_snack"
        assert templates[s["meal"]["template"]["template_id"]].meal_types == ("snack",)
        assert {s["meal"]["target_check"][k] for k in ("energy_kcal", "carbohydrate_g")} == {"within"}
    assert slots(gmp.active(uid), "snack_1") == snacks


def test_b2_a_confirmed_snack_is_kept_in_the_snack_slot_only(gmp):
    uid = ready_patient()
    rid = confirmed_meal(uid, "apple", "snack")
    assert bundle(uid).confirmed_meals.items[0].meal_type == "snack"
    plan = gmp.plan(uid)
    kept = from_meal(plan, rid)
    assert kept and {s["slot_id"] for s in kept} == {"snack_1"} and kept[0]["meal"]["origin"] == "preserved"
    assert from_meal(gmp.active(uid), rid) == kept


def test_b3_unsupported_snack_slots_and_foods_are_refused(gmp):
    uid = ready_patient()
    body = {**TARGETS, "effective_from": "2026-01-01",
            "per_slot": {**TARGETS["per_slot"], "snack_5": TARGETS["per_slot"]["snack_1"]}}
    assert dms("POST", f"/patients/{scenario_data.seq_of(uid)}/nutrition-targets", "doc1", json=body).status_code == 422
    # a food the System Backend knows but the released catalogue does not contain
    rid = confirmed_meal(uid, "dragonfruit", "snack")
    assert bundle(uid).confirmed_meals.items[0].items[0].food_ref == DRAGONFRUIT
    plan = gmp.plan(uid)
    assert DRAGONFRUIT not in foods(plan) and not from_meal(plan, rid)
    path = f"/meal-plans/{plan['plan_id']}/replacements/options"
    assert gmp.post(path, uid, {"day_index": 2, "slot_id": "snack_5"}).status_code == 422
    # a supported slot that this plan does not have: nothing is offered
    assert ok(gmp.post(path, uid, {"day_index": 2, "slot_id": "snack_2"}))["alternatives"] == []
    assert gmp.get(f"/meal-plans/{plan['plan_id']}/replacements/meals?day_index=2&slot_id=snack_2",
                   uid).status_code == 422
    assert gmp.active(uid) == plan


def test_b4_without_snack_targets_there_is_no_snack_and_without_targets_no_plan(gmp):
    uid = ready_patient(snack=False)
    rid = confirmed_meal(uid, "apple", "snack")
    plan = gmp.plan(uid)
    assert {s["slot_id"] for s in slots(plan)} == {"breakfast", "lunch", "dinner"} and not from_meal(plan, rid)

    uid = new_patient()
    put_info(uid, "allergies", allergic_to())
    put_info(uid, "dietary-restrictions", {"confirmed_none": True})
    confirmed_meal(uid, "apple", "snack")
    assert "targets_missing" in reason_codes(gmp.refused(uid)) and gmp.active(uid) is None


def test_b5_a_snack_is_replaced_by_another_snack_and_nothing_else_changes(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    path = f"/meal-plans/{plan['plan_id']}/replacements"
    offered = [a for a in ok(gmp.post(f"{path}/options", uid, {"day_index": 3, "slot_id": "snack_1"}))["alternatives"]
               if a["assessment_id"]]
    assert offered
    res = gmp.post(path, uid, {"request_id": "xb-snack-swap-1", "assessment_id": offered[0]["assessment_id"]})
    new = ok(res, 201)["plan"]
    changed = [(d["day_index"], s["slot_id"]) for d, e in zip(new["days"], plan["days"])
               for s, t in zip(d["slots"], e["slots"]) if s["meal"]["items"] != t["meal"]["items"]]
    assert changed == [(3, "snack_1")] and new["validation"]["passed"]
    assert gmp.active(uid) == new and [v["status"] for v in gmp.history(uid)] == ["active", "superseded"]


def test_b6_four_snacks_a_day_and_several_confirmed_snacks(gmp):
    names = ["snack_1", "snack_2", "snack_3", "snack_4"]                 # the most a patient can have
    uid = ready_patient(**{n: TARGETS["per_slot"]["snack_1"] for n in names[1:]})
    rids = {confirmed_meal(uid, p, "snack") for p in ("apple", "banana")}
    assert {m.meal_record_id for m in bundle(uid).confirmed_meals.items if m.meal_type == "snack"} == rids
    plan = gmp.plan(uid)
    assert all(sorted(s["slot_id"] for s in d["slots"]) == sorted(["breakfast", "lunch", "dinner", *names])
               for d in plan["days"])
    snacks = [s for n in names for s in slots(plan, n)]
    assert len(snacks) == 28 and all(s["meal_type"] == "snack" for s in snacks)
    assert {s["meal"]["target_check"][k] for s in snacks for k in ("energy_kcal", "carbohydrate_g")} == {"within"}
    for rid in rids:                                                     # both are used, and only as snacks
        assert from_meal(plan, rid) and {s["meal_type"] for s in from_meal(plan, rid)} == {"snack"}
    assert gmp.active(uid) == plan


# ========================================================================================= C: allergic patient
def assert_only_verified_foods(gmp, plan, *allergens):
    for ref in foods(plan):
        status = gmp.catalogue.foods[ref].allergen_status
        assert all(status[a] == "absent" for a in allergens), (ref, {a: status[a] for a in allergens})


def test_c1_an_allergy_the_doctor_has_not_reviewed_blocks_the_plan(gmp):
    """Open decision D3: an unreviewed allergy is refused today. This test records that behaviour; it decides nothing."""
    uid = ready_patient("tree_nuts", reviewed=False)
    a = bundle(uid).allergies
    assert (a.status, a.source, a.allergens) == ("unknown", "patient_reported_unreviewed", ())
    assert "allergy_information_missing" in reason_codes(gmp.refused(uid)) and gmp.active(uid) is None


@pytest.fixture
def accepting_dms(monkeypatch, tmp_path):
    """A second System Backend with its two GMP_ACCEPT_UNREVIEWED_PATIENT_* settings ON (they are off by default)."""
    folder = Path(os.environ["DMS_INTEGRATION_EXPECTED_DMS_DIR"])
    python = next(p for p in (folder / ".venv/Scripts/python.exe", folder / ".venv/bin/python") if p.is_file())
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    with (tmp_path / "dms.txt").open("w") as log:
        server = subprocess.Popen(
            [str(python), "-B", str(GMP_DIR / "integration" / "dms_test_server.py"), "--dms-dir", str(folder),
             "--port", str(port)], cwd=folder, stdout=log, stderr=subprocess.STDOUT, env={
                **{k: v for k, v in os.environ.items() if k != "PYTHONPATH"}, "DMS_GMP_INTEGRATION_TEST": "1",
                "GMP_SERVICE_SECRET": os.environ["DMS_GMP_SERVICE_SECRET"],
                "GMP_ACCEPT_UNREVIEWED_PATIENT_ALLERGIES": "true", "GMP_ACCEPT_UNREVIEWED_PATIENT_RESTRICTIONS": "true"})
        try:
            def ready():
                assert server.poll() is None, (tmp_path / "dms.txt").read_text()
                try:
                    return httpx.get(f"{url}/health", timeout=1).status_code == 200
                except httpx.HTTPError:
                    return False
            wait_until(ready, seconds=90)
            monkeypatch.setattr(sys.modules[__name__], "URL", url)
            yield url
        finally:
            server.terminate()
            server.wait(15)


def test_c1b_with_the_setting_on_an_unreviewed_allergy_is_used_and_still_protects_the_patient(gmp, accepting_dms):
    """The other side of open decision D3, so that both behaviours are known. It changes no default and decides nothing."""
    gmp.source = SystemBackendClient(accepting_dms)
    uid = ready_patient(reviewed=False)                                  # "no allergies", not reviewed by the doctor
    assert bundle(uid).allergies.status == "provided" and gmp.plan(uid)

    uid = ready_patient("tree_nuts", reviewed=False)
    a = bundle(uid).allergies
    assert (a.status, a.source, a.allergens) == ("provided", "patient_reported", ("tree_nuts",))
    add_safe_meals(uid)
    nuts = confirmed_meal(uid, "walnuts_apple", "snack", hours_ago=2)
    for p in ("apple", "banana"):
        confirmed_meal(uid, p, "snack")
    plan = gmp.plan(uid)
    assert not from_meal(plan, nuts)
    assert_only_verified_foods(gmp, plan, "tree_nuts")

    uid = ready_patient(reviewed=False)                                  # an allergy without a food group still blocks
    put_info(uid, "allergies", {"allergens": [], "other_allergies": ["kiwi"]}, reviewed=False)
    assert "allergy_information_missing" in reason_codes(gmp.refused(uid))


def test_c1c_an_allergy_entered_after_the_plan_gives_a_new_plan_without_a_doctor(gmp, accepting_dms):
    """Project lead, 2 January 2027: the allergy counts at once, and GMP makes a new plan. In DMS this needs the setting."""
    gmp.source = SystemBackendClient(accepting_dms)
    uid = ready_patient(snack=False, reviewed=False)
    old = gmp.plan(uid)
    put_info(uid, "allergies", allergic_to("tree_nuts"), reviewed=False)
    def renew():
        return gmp.post("/meal-plans/renew", uid, {"request_id": f"xb-{uuid.uuid4().hex}", "plan_id": old["plan_id"]})
    res = renew()                                                        # too few meals: the meal types are named
    assert res.status_code == 200 and "breakfast" in res.json()["missing_meals"], res.text
    shown = gmp.get("/meal-plans/active", uid).json()
    assert shown["plan"] == old and shown["allergy_check"] == "changed"  # the app hides the meals
    add_safe_meals(uid)
    res = renew()
    assert res.status_code == 201, res.text
    new = res.json()["plan"]
    assert new["validation"]["passed"] and len(new["days"]) == 7 and gmp.active(uid) == new
    assert_only_verified_foods(gmp, new, "tree_nuts")


def test_c2_a_reviewed_allergy_reaches_the_engine_and_only_verified_foods_are_planned(gmp):
    uid = ready_patient("tree_nuts", snack=False)
    assert bundle(uid).allergies.allergens == ("tree_nuts",)
    # every breakfast template has a processed food whose tree-nut status is unknown: refused, with the reason
    refusal = gmp.refused(uid)
    text = json.dumps(refusal)
    assert refusal["reasons"] and "breakfast" in text and "allerg" in text, text

    safe = add_safe_meals(uid)
    plan = gmp.plan(uid)                                                 # possible with the patient's own safe meals
    assert {s["meal"]["source_meal"]["meal_record_id"] for s in slots(plan, "breakfast")} == safe
    assert_only_verified_foods(gmp, plan, "tree_nuts")
    assert_only_verified_foods(gmp, gmp.active(uid), "tree_nuts")


def test_c3_the_patients_own_meals_with_an_unsafe_or_unverified_food_are_not_used(gmp):
    uid = ready_patient("tree_nuts")
    add_safe_meals(uid)
    snacks = {confirmed_meal(uid, p, "snack") for p in ("apple", "banana")}
    nuts = confirmed_meal(uid, "walnuts_apple", "snack", hours_ago=2)    # newest snack; contains the allergen
    bread = confirmed_meal(uid, "eggs_bread", "breakfast", hours_ago=2)  # newest breakfast; bread: status unknown
    status = gmp.catalogue.foods
    assert status[WALNUTS].allergen_status["tree_nuts"] == "present"
    assert status[BREAD].allergen_status["tree_nuts"] == "unknown"
    plan = gmp.plan(uid)
    assert not from_meal(plan, nuts) and not from_meal(plan, bread) and not {WALNUTS, BREAD} & foods(plan)
    assert {s["meal"]["source_meal"]["meal_record_id"] for s in slots(plan, "snack_1")} == snacks
    assert_only_verified_foods(gmp, plan, "tree_nuts")

    other = ready_patient()                                              # the same meals without the allergy ARE used
    nuts, bread = confirmed_meal(other, "walnuts_apple", "snack"), confirmed_meal(other, "eggs_bread", "breakfast")
    plan = gmp.plan(other)
    assert from_meal(plan, nuts) and from_meal(plan, bread)


def test_c4_an_allergy_outside_the_supported_groups_blocks_the_plan(gmp):
    uid = ready_patient()
    assert gmp.plan(uid)
    put_info(uid, "allergies", {"allergens": [{"code": "milk"}], "other_allergies": ["kiwi"]})
    a = bundle(uid).allergies
    assert (a.status, a.source) == ("unknown", "allergy_outside_supported_codes")
    assert "allergy_information_missing" in reason_codes(gmp.refused(uid))


def test_c5_a_restriction_without_evidence_blocks_the_plan(gmp):
    uid = ready_patient()
    put_info(uid, "dietary-restrictions", {"restrictions": [{"code": "vegetarian", "kind": "preference"}]})
    assert bundle(uid).dietary_restrictions.status == "provided"
    refusal = gmp.refused(uid)                                           # no food has verified dietary evidence
    assert refusal["reasons"] and gmp.active(uid) is None


def test_c6_a_refusal_is_recorded_and_repeated_not_recomputed(gmp):
    uid = ready_patient("tree_nuts", snack=False)
    first = gmp.refused(uid, rid="xb-allergy-refusal-1")
    add_safe_meals(uid)
    assert gmp.refused(uid, rid="xb-allergy-refusal-1") == first         # the same request: the stored answer
    assert gmp.plan(uid, rid="xb-allergy-refusal-2")                     # a new request uses the new data


def test_c7_an_allergy_entered_after_the_plan_stops_a_replacement(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    path = f"/meal-plans/{plan['plan_id']}/replacements"
    offered = ok(gmp.post(f"{path}/options", uid, {"day_index": 2, "slot_id": "breakfast"}))["alternatives"]
    offered = [a for a in offered if a["assessment_id"]]
    assert offered
    put_info(uid, "allergies", allergic_to("milk", "eggs", "cereals_containing_gluten"))
    res = gmp.post(path, uid, {"request_id": "xb-late-allergy-1", "assessment_id": offered[0]["assessment_id"]})
    assert res.status_code in (200, 409) and res.json()["status"] != "replaced", res.text
    assert gmp.active(uid) == plan and len(gmp.history(uid)) == 1


def test_c8_an_allergy_that_changed_after_the_plan_is_reported_with_the_plan(gmp):
    uid, other = ready_patient(), ready_patient()
    plan, others = gmp.plan(uid), gmp.plan(other)

    def check(who=uid):
        got = ok(gmp.get("/meal-plans/active", who))
        assert got["plan"] == (plan if who == uid else others)           # the stored plan is never changed
        return got["allergy_check"]
    assert check() == "unchanged"
    put_info(uid, "dietary-restrictions", {"confirmed_none": True})      # other information is no change
    assert check() == "unchanged"
    entered = put_info(uid, "allergies", allergic_to("milk"), reviewed=False)
    assert check() == "changed"                                          # entered, not reviewed by the doctor yet
    ok(dms("POST", f"/patients/{scenario_data.seq_of(uid)}/patient-info/allergies/review", "doc1",
           json={"supplied_at": entered["supplied_at"]}))
    assert check() == "changed" and check(other) == "unchanged"
    put_info(uid, "allergies", allergic_to())
    assert check() == "unchanged"                                        # the same information as for the plan again
    gmp.source = SystemBackendClient("http://127.0.0.1:9", timeout=1)
    assert check() == "not_checked"


# =============================================================================== D: patient information (via API)
def test_d1_what_the_patient_enters_is_what_gmp_receives(gmp):
    uid, other = new_patient(), new_patient()
    b = bundle(uid)
    assert {b.allergies.status, b.dietary_restrictions.status, b.sex.status, b.height.status, b.weight.status,
            b.nutrition_targets.status} == {"not_collected"}
    put_info(uid, "allergies", {"allergens": [{"code": "milk", "details": "SYNTHETIC"}, {"code": "fish"}]})
    put_info(uid, "dietary-restrictions", {"confirmed_none": True})
    ok(dms("PUT", "/me/patient-info/sex", uid, json={"value": "declined"}))
    today = datetime.now(timezone.utc).date()
    for value, days in ((81.0, 9), (79.5, 1)):
        ok(dms("POST", "/me/patient-info/measurements", uid, json={
            "kind": "weight", "value": value, "unit": "kg", "measured_on": (today - timedelta(days=days)).isoformat()}),
           201)
    stored, b = ok(dms("GET", "/me/patient-info", uid)), bundle(uid)
    assert stored["patient_uid"] == b.patient_id == uid
    assert {a["code"] for a in stored["sections"]["allergies"]["data"]["allergens"]} == set(b.allergies.allergens) \
        == {"milk", "fish"}
    assert (b.dietary_restrictions.status, b.dietary_restrictions.items) == ("provided", ()) and b.sex.status != "not_collected"
    assert (b.weight.value, b.weight.unit) == (79.5, "kg") and b.height.status == "not_collected"   # newest; no default
    assert bundle(other).allergies.status == bundle(other).weight.status == "not_collected"
    assert not any(ok(dms("GET", "/me/patient-info", other))["sections"].values())


@pytest.mark.parametrize("method,path,body", [
    ("PUT", "allergies", {}),                                                       # empty is not "none"
    ("PUT", "allergies", {"confirmed_none": True, "allergens": [{"code": "milk"}]}),  # contradiction
    ("PUT", "allergies", {"allergens": [{"code": "chocolate"}]}),                   # not a supported group
    ("PUT", "allergies", {"allergens": [{"code": "milk"}, {"code": "milk"}]}),
    ("PUT", "allergies", {"confirmed_none": True, "patient_uid": "x-std-01"}),      # an identity in the body
    ("PUT", "dietary-restrictions", {"restrictions": [{"code": "vegan"}]}),         # kind missing
    ("PUT", "sex", {"value": "unknown"}),
    ("POST", "measurements", {"kind": "height", "value": 1.7, "unit": "m", "measured_on": "2026-01-01"}),
    ("POST", "measurements", {"kind": "weight", "value": -70, "unit": "kg", "measured_on": "2026-01-01"}),
    ("POST", "measurements", {"kind": "weight", "value": 70, "unit": "kg", "measured_on": "2999-01-01"}),
    ("POST", "measurements", {"kind": "weight", "value": 70, "unit": "kg"})])
def test_d2_invalid_or_incomplete_input_is_refused_and_not_stored(gmp, method, path, body):
    uid = "x-std-60"                                       # shared: every request here must leave it untouched
    assert dms(method, f"/me/patient-info/{path}", uid, json=body).status_code == 422
    info = ok(dms("GET", "/me/patient-info", uid))
    assert not any(info["sections"].values()) and not info["measurements"]
    assert bundle(uid).allergies.status == bundle(uid).weight.status == "not_collected"


def test_d3_only_the_patient_and_the_linked_doctor_can_enter_or_read(gmp):
    uid = new_patient()
    n, body = scenario_data.seq_of(uid), allergic_to("eggs")
    for who, code in (("doc1", 403), ("care1", 403), ("nobody", 403), (None, 401)):    # nobody: no DMS profile
        assert dms("PUT", "/me/patient-info/allergies", who, json=body).status_code == code, who
    bad = {"Authorization": "Bearer not-a-token"}
    assert httpx.put(f"{URL}/api/v1/me/patient-info/allergies", json=body, headers=bad).status_code == 401
    record = put_info(uid, "allergies", body, reviewed=False)
    for who, code in (("doc2", 404), (uid, 403), ("care1", 403), (None, 401)):
        assert dms("GET", f"/patients/{n}/patient-info", who).status_code == code, who
        assert dms("POST", f"/patients/{n}/patient-info/allergies/review", who,
                   json={"supplied_at": record["supplied_at"]}).status_code == code, who
    assert bundle(uid).allergies.status == "unknown"                     # nobody else could review it
    assert ok(dms("GET", f"/patients/{n}/patient-info", "doc1"))["patient_uid"] == uid


def test_d4_a_change_after_the_review_needs_a_new_review(gmp):
    uid = ready_patient()
    assert gmp.plan(uid)
    old = put_info(uid, "allergies", allergic_to("eggs"), reviewed=False)
    assert bundle(uid).allergies.status == "unknown"
    assert "allergy_information_missing" in reason_codes(gmp.refused(uid))
    put_info(uid, "allergies", allergic_to("milk"), reviewed=False)      # the doctor still looks at the older version
    assert dms("POST", f"/patients/{scenario_data.seq_of(uid)}/patient-info/allergies/review", "doc1",
               json={"supplied_at": old["supplied_at"]}).status_code == 409
    assert bundle(uid).allergies.status == "unknown"


def test_d5_missing_medication_information_is_not_read_as_none(gmp):
    """Open decision D6: a patient without any prescription record cannot state "no medication"; refused today."""
    uid = ready_patient(kind="x-norx")
    assert bundle(uid).medications.status == "not_collected"
    assert "medication" in json.dumps(gmp.refused(uid)["reasons"])


# ============================================================================================ E: D1 boundaries
def test_e1_only_the_linked_doctor_views_and_clears_the_hold(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    gmp.put_on_hold(uid)
    active, view = gmp.active(uid), f"/clinician/patients/{uid}/hold"
    clear = {"patient_uid": uid, "decision_reference": "SYNTHETIC decision 1"}
    for who in ("doc2", uid, "care1", "x-std-59"):                       # unlinked doctor, the patient, others
        for res in (gmp.get(view, who), gmp.post("/meal-plans/holds/clear", who, clear)):
            assert res.status_code == 403 and "holds" not in res.json(), who
    assert gmp.http.get(f"/gmp{view}").status_code == 401
    assert gmp.http.post("/gmp/meal-plans/holds/clear", json=clear).status_code == 401
    assert gmp.state(uid).active_hold is not None                        # nobody cleared it

    seen = ok(gmp.get(view, "doc1"))                                     # 1: the active hold
    assert seen["active_hold"]["status"] == "active" and seen["doctor_evaluation_required"]
    assert gmp.request(uid).json()["status"] == "on_hold" and gmp.active(uid) == active
    assert gmp.post("/meal-plans/holds/clear", "doc1", {**clear, "decision_reference": "  "}).status_code == 422
    assert ok(gmp.post("/meal-plans/holds/clear", "doc1", clear))["status"] == "cleared"    # 2: documented clearance
    after = ok(gmp.get(view, "doc1"))                                    # 3: the history
    assert after["active_hold"] is None and len(after["holds"]) == 1
    assert (after["holds"][0]["cleared_by"], after["holds"][0]["decision_reference"]) == \
        ("doc1", "SYNTHETIC decision 1")
    assert gmp.plan(uid)["plan_id"] not in (plan["plan_id"], active["plan_id"])             # planning works again


def test_e2_a_patient_without_a_doctor_exposes_nothing(gmp):
    uid = new_patient("x-nolink")
    for who in ("doc1", "doc2"):
        assert gmp.get(f"/clinician/patients/{uid}/hold", who).status_code == 403


def test_e3_removed_doctor_routes_stay_removed_and_patient_functions_work(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    query = f"duration_days=7&start_date={plan['days'][0]['date']}&time_zone={TZ}"
    for path in ("assessment-preview", "assessment", "plans/history", "plans/active", f"plans/{plan['plan_id']}",
                 "replacements", "approve"):
        for who in ("doc1", uid):
            assert gmp.get(f"/clinician/patients/{uid}/{path}?{query}", who).status_code == 404, path
    assert gmp.get(f"/meal-plans/{plan['plan_id']}", "doc1").status_code == 404   # the patient route is no way round
    mine = ok(gmp.get(f"/meal-plans/assessment?{query}", uid))            # the patient's own assessment is unchanged
    assert mine["status"] == "assessed" and mine["assessment"]
    assert gmp.get(f"/meal-plans/assessment?{query}", "doc1").status_code == 403
    assert gmp.active(uid) == plan


# ============================================================================================ F: failure handling
def stored_documents(gmp):
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        return {n: len(gmp.store._db.collection(getattr(plan_store, n)).get()) for n in PLAN_COLLECTIONS}
    return {n: len(gmp.store.query(getattr(plan_store, n), {})) for n in PLAN_COLLECTIONS}


def test_f1_invalid_identity_or_fields_store_nothing(gmp):
    uid = ready_patient()
    today = datetime.now(ZoneInfo(TZ)).date()
    body = {"request_id": "xb-field-check-1", "duration_days": 7, "start_date": today.isoformat(), "time_zone": TZ}
    assert gmp.http.post("/gmp/meal-plans", json=body).status_code == 401
    for token in ("not-a-token", f"it-expired-{uid}"):
        assert gmp.http.post("/gmp/meal-plans", json=body, headers=H(token)).status_code == 401
    assert gmp.http.post("/gmp/meal-plans", json=body, headers=H(f"it-revoked-{uid}")).status_code == 403
    for who in ("doc1", "care1", "nobody"):
        assert gmp.request(who).status_code == 403, who
    for over in ({"duration_days": 10}, {"start_date": "soon"}, {"request_id": "x"}, {"patient_id": "x-std-01"},
                 {"allergies": []}):
        assert gmp.request(uid, **over).status_code == 422, over
    assert gmp.http.post("/gmp/meal-plans", json={"request_id": "xb-field-check-2"},
                         headers=H(f"it-{uid}")).status_code == 422
    assert stored_documents(gmp)["HEADERS"] == 0 and gmp.active(uid) is None


def test_f2_an_unreachable_system_backend_changes_nothing(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid)
    gmp.put_on_hold(uid)
    active, before = gmp.active(uid), stored_documents(gmp)
    gmp.source = SystemBackendClient("http://127.0.0.1:9")               # nothing listens here
    clear = {"patient_uid": uid, "decision_reference": "SYNTHETIC decision"}
    assert gmp.post("/meal-plans/holds/clear", "doc1", clear).status_code == 503       # no proof of the link: no clearance
    assert gmp.get(f"/clinician/patients/{uid}/hold", "doc1").status_code == 503
    other = ready_patient()
    res = gmp.request(other, rid="xb-retry-later-1")
    assert (res.status_code, res.json()["status"]) == (503, "retry_later") and uid not in res.text
    assert gmp.state(uid).active_hold is not None and gmp.active(uid) == active != plan
    assert stored_documents(gmp)["HEADERS"] == before["HEADERS"]
    gmp.source = SystemBackendClient(URL)                                # the same request succeeds later
    assert gmp.plan(other, rid="xb-retry-later-1") == gmp.active(other)


def test_f3_a_storage_failure_leaves_the_current_plan_and_the_retry_creates_one_plan(gmp, monkeypatch):
    uid = ready_patient()
    plan = gmp.plan(uid)
    cls, real = type(gmp.store), type(gmp.store).create

    def fail(self, coll, doc_id, data):
        if coll == plan_store.DAYS:
            raise StoreError("SYNTHETIC storage failure")
        return real(self, coll, doc_id, data)
    with monkeypatch.context() as m:
        m.setattr(cls, "create", fail)
        res = gmp.request(uid, rid="xb-storage-1")
        assert (res.status_code, res.json()["status"]) == (503, "retry_later")
        assert "SYNTHETIC" not in res.text                               # no internal detail in the answer
    assert gmp.active(uid) == plan and len(gmp.history(uid)) == 1
    new = gmp.plan(uid, rid="xb-storage-1")
    assert gmp.active(uid) == new and len(gmp.history(uid)) == 2


def test_f4_the_same_request_twice_is_one_plan(gmp):
    uid = ready_patient()
    plan = gmp.plan(uid, rid="xb-same-request")
    again = gmp.request(uid, rid="xb-same-request")
    assert again.status_code == 200 and again.json()["plan"] == plan and len(gmp.history(uid)) == 1
    assert gmp.request(uid, rid="xb-same-request", duration_days=14).status_code == 409   # other content, same id
    rid, first = upload(uid, "apple")
    ok(first, 201)
    _, second = upload(uid, "eggs_banana", rid)                          # the photo is not analysed a second time
    assert ok(second)["ai_result"] == first.json()["ai_result"]
    ok(confirm(uid, rid, "snack"))
    ok(confirm(uid, rid, "snack"))
    assert [m.revision for m in bundle(uid).confirmed_meals.items] == [2]


def test_f5_requests_at_the_same_time_leave_one_active_plan(gmp):
    uid, n = ready_patient(), 4
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        same = list(pool.map(lambda _: gmp.request(uid, rid="xb-parallel-same"), range(n)))
    made = [x.json()["plan"]["plan_id"] for x in same if x.json()["status"] == "generated"]
    assert made and len(set(made)) == 1 and {x.status_code for x in same} <= {200, 201, 409, 503}
    assert [v["plan_id"] for v in gmp.history(uid)] == made[:1]
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        different = list(pool.map(lambda i: gmp.request(uid, rid=f"xb-parallel-{i}"), range(n)))
    made += [x.json()["plan"]["plan_id"] for x in different if x.status_code == 201]
    assert {x.status_code for x in different} <= {201, 409, 503}
    versions = gmp.history(uid)
    assert {v["plan_id"] for v in versions} == set(made)                 # every answer "generated" is a stored version
    assert [v["status"] for v in versions].count("active") == 1
    assert [v["version_number"] for v in versions] == list(range(len(versions), 0, -1))
    assert gmp.active(uid)["plan_id"] == versions[0]["plan_id"]


def test_f6_a_repeated_glucose_event_counts_once_and_failures_do_not_clear_the_hold(gmp, monkeypatch):
    uid = ready_patient()
    gmp.plan(uid)
    assert gmp.event(uid, event_id="xb-critical-1").json()["action"] == "episode_opened"
    versions = len(gmp.history(uid))
    assert versions == 2                                                 # one automatic regeneration
    gmp.event(uid, event_id="xb-critical-1")                             # delivered again
    assert gmp.state(uid).active_hold is None and len(gmp.history(uid)) == versions
    assert gmp.event(uid, event_id="xb-critical-2").json()["action"] == "hold_set"

    clear = {"patient_uid": uid, "decision_reference": "SYNTHETIC decision"}
    with monkeypatch.context() as m:
        def fail(self, *a, **k):
            raise StoreError("SYNTHETIC storage failure")
        for name in ("replace", "update", "create"):
            if hasattr(type(gmp.store), name):
                m.setattr(type(gmp.store), name, fail)
        assert gmp.post("/meal-plans/holds/clear", "doc1", clear).status_code == 503
    assert gmp.state(uid).active_hold is not None
    ok(dms("PUT", "/me/patient-info/sex", uid, json={"value": "male"}))  # new patient information does not clear it
    assert gmp.request(uid).status_code == 409 and len(gmp.history(uid)) == versions
    assert ok(gmp.post("/meal-plans/holds/clear", "doc1", clear))["status"] == "cleared"
    assert gmp.post("/meal-plans/holds/clear", "doc1", clear).status_code == 409           # nothing left to clear
    assert len(gmp.state(uid).holds) == 1


def test_f7_a_bundle_about_someone_else_is_never_used(gmp):
    uid, other = ready_patient(), ready_patient("milk")

    class Mixed:                                                         # a System Backend fault: the wrong patient
        def fetch_bundle(self, identity):
            return bundle(other)
    gmp.source = Mixed()
    res = gmp.request(uid)
    assert res.status_code >= 400 and other not in res.text and gmp.active(uid) is None
    assert gmp.event(uid).status_code == 202                             # the event path still takes the right bundle


# ================================================================================= G: operating the two backends
def test_g1_when_the_system_backend_stops_the_monitor_tells_somebody(gmp, tmp_path):
    """The real chain: patient requests fail because the System Backend cannot be reached, the monitor (its own process)
    sees it in GMP's counters over HTTP and delivers an alert. The alert service is a local stand-in: which real service
    receives alerts is not chosen."""
    from test_gmp_monitoring import TOKEN, Receiver
    from app.gmp.meal_plans.metrics import metrics
    from app.gmp.meal_plans.monitor import parse
    uid, alerts = ready_patient(), Receiver()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    gmp.setenv("DMS_GMP_METRICS_TOKEN", TOKEN)
    metrics.reset()
    thread.start()
    monitor = None
    try:
        wait_until(lambda: server.started)
        url = f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
        monitor = subprocess.Popen(
            [sys.executable, "-B", "-m", "app.gmp.meal_plans.monitor", "--url", url, "--interval", "0.5"],
            cwd=GMP_DIR, stdout=(tmp_path / "monitor.txt").open("w"), env={
                **os.environ, "DMS_GMP_METRICS_TOKEN": TOKEN, "DMS_GMP_ALERT_LIMITS": "unavailable=1",
                "DMS_GMP_ALERT_URL": f"{alerts.url}/alerts", "DMS_GMP_ALERT_TOKEN": "synthetic-alert-token"})
        route = ("route", "/gmp/internal/metrics")
        checks = lambda: sum(n for (_, labels), n in parse(metrics.render()).items() if route in labels)   # noqa: E731
        wait_until(lambda: checks() >= 2)                                # the monitor has its starting point
        plan = gmp.plan(uid)
        seen = checks()
        wait_until(lambda: checks() >= seen + 2)
        assert alerts.got == []                                          # normal use: nobody is disturbed

        gmp.source = SystemBackendClient("http://127.0.0.1:9")           # the System Backend is gone
        assert [gmp.request(uid).status_code for _ in range(3)] == [503] * 3
        wait_until(lambda: sum(a["count"] for a in alerts.accepted()) >= 3 or len(alerts.got) > 5)
        assert {a["alert"] for a in alerts.accepted()} == {"unavailable"}
        assert uid not in json.dumps(alerts.got) and TOKEN not in json.dumps(alerts.got)
        gmp.source = SystemBackendClient(URL)
        assert gmp.active(uid) == plan and gmp.plan(uid)                 # it works again

        server.should_exit = True                                        # GMP itself stops: that is reported as well
        thread.join(15)
        wait_until(lambda: "unreachable" in {a["alert"] for a in alerts.accepted()})
    finally:
        if monitor:
            monitor.kill()
            monitor.wait(10)
        server.should_exit = True
        thread.join(15)
        alerts.http.shutdown()
        alerts.http.server_close()
        metrics.reset()


def wait_until(condition, seconds=30):
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "it did not happen in time"
        time.sleep(0.05)


def test_g2_after_a_total_loss_the_scheduled_backup_brings_back_plans_and_holds(gmp, tmp_path):
    """The recovery drill of DEPLOYMENT.md section 7a with both backends: the scheduled backup, an EMPTY new database,
    and the patients and the doctor continue. Losing the System Backend's own data is not covered: DMS backs that up."""
    calm, held = ready_patient(), ready_patient()
    gmp.plan(calm)
    replaced = gmp.plan(calm)
    gmp.plan(held)
    gmp.put_on_hold(held)
    before = {u: (gmp.active(u), gmp.history(u), gmp.state(u)) for u in (calm, held)}
    report = backup.rotate(gmp.store, str(tmp_path), 7, datetime.now(timezone.utc))
    assert report["valid"] and report["unreadable"] == []
    lost = gmp.plan(calm)                                                # made after the backup: this one IS lost

    gmp.store = empty_database(tmp_path)
    app.dependency_overrides[get_store] = lambda: gmp.store
    assert gmp.active(calm) is None and gmp.active(held) is None         # everything is gone
    done = backup.restore(gmp.store, backup.read_lines(report["file"]))
    assert done["restored"] and done["conflicts"] == [] and done["created"] == report["documents"]
    assert {u: (gmp.active(u), gmp.history(u), gmp.state(u)) for u in (calm, held)} == before
    assert gmp.active(calm) == replaced != lost

    assert gmp.request(held).status_code == 409 and gmp.request(held).json()["status"] == "on_hold"
    view = ok(gmp.get(f"/clinician/patients/{held}/hold", "doc1"))       # the link is proved by the System Backend
    assert view["active_hold"]["status"] == "active"
    clear = {"patient_uid": held, "decision_reference": "SYNTHETIC decision after the restore"}
    assert gmp.post("/meal-plans/holds/clear", "doc2", clear).status_code == 403
    assert ok(gmp.post("/meal-plans/holds/clear", "doc1", clear))["status"] == "cleared"
    for uid in (calm, held):                                             # both continue; the numbering goes on
        gmp.plan(uid)
        assert [v["version_number"] for v in gmp.history(uid)] == list(range(len(before[uid][1]) + 1, 0, -1))
    again = backup.rotate(gmp.store, str(tmp_path), 7, datetime.now(timezone.utc) + timedelta(seconds=2))
    assert again["valid"] and again["unreadable"] == [] and again["documents"] > report["documents"]


def empty_database(tmp_path):
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):                        # the emulator's database is emptied
        from test_gmp_meal_plans_firestore import _clear, emulator_store
        _clear()
        return emulator_store().with_operation_timeout(plan_store.DEFAULT_GMP_TIMEOUT_SECONDS)
    from app.store import SqliteStore
    return SqliteStore(str(tmp_path / "new.db"))


def test_g3_the_check_of_a_hosted_service_passes_for_both_backends_together(gmp, tmp_path, monkeypatch):
    """REHEARSAL of integration/staging_check.py with a synthetic release: sign-in to stored plan, isolation, doctor."""
    import base64

    import test_gmp_staging_check as staging

    from app.gmp.meal_plans import metrics
    from app.gmp.meal_plans.identity import InvalidIdentity
    gmp.use("wide")
    uid, other = ready_patient(), new_patient("x-nolink")

    def token(uid):                                       # the test token both backends know, with a real token's claims
        claims = json.dumps({"aud": staging.PROJECT, "sub": uid}).encode()
        return f"it-{uid}.{base64.urlsafe_b64encode(claims).rstrip(b'=').decode()}.synthetic"

    class Verifier:
        def verify(self, value):
            uid = scenario_data.token_uid(value)
            if uid is None or value != token(uid):
                raise InvalidIdentity("unknown token, or its claims were changed")
            return VerifiedIdentity(uid=uid, token=value)
    app.dependency_overrides[r.get_token_verifier] = lambda: Verifier()
    monkeypatch.setenv(metrics.TOKEN_ENV, staging.METRICS)
    staging.production_cors(monkeypatch)
    accounts = dict(zip(staging.UIDS, (uid, other, "doc1")))
    with staging.served() as url, staging.sign_in_service(accounts, token) as sign_in:
        code, got, report = staging.check(url, sign_in, tmp_path, "--idle-seconds", "1")
    app.middleware_stack = None
    app.dependency_overrides[r.get_token_verifier] = lambda: ItVerifier()
    assert {k for k, v in got.items() if v[0] != "PASS"} == {"https_only"} and code == 3, got       # http: a rehearsal
    assert got["generation"][1].startswith("plan stored") and "404" in got["isolation"][1]
    assert len(gmp.history(uid)) == 1 and gmp.history(other) == [] and report["slowest_seconds"] < 60


SEND = """import json, sys
import httpx
from app.schemas.gmp_patient_data import PatientDataBundle
from app.services import gmp_events
x = json.load(sys.stdin)
out = []
for event in x["events"]:
    try:
        out.append(gmp_events.send_glucose_event(event, PatientDataBundle.model_validate(x["bundle"]), http=httpx,
                                                 base_url=x["url"]))
    except gmp_events.GmpUnavailable as exc:
        out.append(["unavailable", str(exc)])
print(json.dumps([gmp_events.__file__, out]))
"""


def test_g4_the_system_backends_own_sender_is_understood_by_gmp(gmp):
    """The System Backend HAS a function that sends classified readings; nothing calls it yet (decision D7, and a place
    where readings arrive). Here that real function, with its own signature and bundle, talks to GMP's real address."""
    import test_gmp_staging_check as staging
    dms_dir = Path(os.environ["DMS_INTEGRATION_EXPECTED_DMS_DIR"])
    python = next(p for p in (dms_dir / ".venv/Scripts/python.exe", dms_dir / ".venv/bin/python") if p.is_file())
    uid = ready_patient()
    first = gmp.plan(uid)
    gmp.ahead += timedelta(minutes=5)

    def send(events, url, **env):
        """-> what the sender reports for each event"""
        p = subprocess.run([str(python), "-B", "-c", SEND], cwd=dms_dir, capture_output=True, text=True, timeout=60,
                           input=json.dumps({"events": events, "url": url,
                                             "bundle": bundle(uid).model_dump(mode="json")}),
                           env={**os.environ, "PYTHONPATH": "", "GMP_SERVICE_SECRET": os.environ["DMS_GMP_SERVICE_SECRET"],
                                **env})
        assert p.returncode == 0, p.stderr[-1500:]
        module, out = json.loads(p.stdout.splitlines()[-1])
        assert Path(module).resolve().is_relative_to(dms_dir.resolve())                 # the System Backend's own code
        return out

    def reading(n, classification, minutes):
        at = datetime.now(timezone.utc) + timedelta(minutes=minutes)
        return {"event_id": f"ev-{uid}-{n}", "patient_id": uid, "reading_id": f"rd-{uid}-{n}",
                "measured_at": at.isoformat(), "classification": classification,
                "classification_source": "SYNTHETIC classifier"}
    critical = reading(2, "critical", 1)
    with staging.served() as url:
        assert send([critical], url, GMP_SERVICE_SECRET="another-synthetic-secret-0123456789-abcdef")[0][0] == 401
        assert gmp.active(uid) == first and not gmp.state(uid).episodes                 # a wrong secret changes nothing
        out = send([reading(1, "normal", 0), critical, critical], url)
        assert [x[0] for x in out] == [202] * 3
        assert [x[1]["action"] for x in out] == ["recorded", "episode_opened", "duplicate"]
        deadline = time.time() + 30
        while gmp.active(uid) == first and time.time() < deadline:                      # GMP regenerates by itself
            time.sleep(0.2)
        assert gmp.active(uid)["plan_id"] != first["plan_id"] and gmp.state(uid).active_hold is None
        assert send([{**critical, "event_id": "ev-other", "classification": "very high"}], url)[0][0] == 422
    assert send([reading(3, "critical", 2)], url)[0][0] == "unavailable"                # GMP is stopped: sent again later


# ================================================== H: the patient's own data decide (SYNTHETIC protocol and attributes)
@pytest.fixture
def protocol(gmp, tmp_path, monkeypatch):
    """A target protocol with made-up values, registered in this process only. No protocol is released (decision D4)."""
    from dms_ml.meal_plan import targets
    from dms_ml.meal_plan.target_protocol import TargetProtocol
    p = TargetProtocol(
        protocol_id="synthetic-protocol", version="1.0.0", released_by="synthetic-release-owner",
        released_at=datetime(2026, 12, 28, tzinfo=timezone.utc), source="SYNTHETIC integration-test values",
        bmr_equation="mifflin_st_jeor_1990", activity_factor=1.2, carbohydrate_percent_of_energy=45.0,
        bmi_bands=[{"bmi_from": 30, "bmi_to": 60, "energy_factor": 0.8, "note": "SYNTHETIC band"}],
        slot_distribution={"breakfast": 0.3, "lunch": 0.35, "dinner": 0.35}, tolerance_percent=40.0,
        min_age_years=18, max_age_years=100)
    path = tmp_path / "protocol.json"
    path.write_text(p.model_dump_json(), encoding="utf-8")
    gmp.setenv("DMS_GMP_TARGET_PROTOCOL_PATH", str(path))
    gmp.setenv("DMS_GMP_TARGET_PROTOCOL_SHA256", p.sha256)
    monkeypatch.setitem(targets.RELEASED_TARGET_PROTOCOLS, (p.protocol_id, p.version), p.sha256)
    gmp.use("wide")
    return p


def expected_energy(uid, sex_term, height, weight):
    """The daily range, worked out here from what the patient entered in the System Backend."""
    born, today = bundle(uid).date_of_birth.value, datetime.now(ZoneInfo(TZ)).date()
    age = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    kcal = (10 * weight + 6.25 * height - 5 * age + sex_term) * 1.2 * (0.8 if weight / (height / 100) ** 2 >= 30 else 1)
    return pytest.approx((kcal * 0.6, kcal * 1.4), abs=0.06)


def energy_range(plan):
    r = plan["targets_used"]["daily"]["energy_kcal"]
    return r["minimum"], r["maximum"]


def test_h1_age_sex_height_weight_and_bmi_decide_the_targets_without_a_doctor(gmp, protocol):
    uid = ready_patient(targets=False)
    assert bundle(uid).nutrition_targets.status == "not_collected"
    first = gmp.plan(uid)
    assert energy_range(first) == expected_energy(uid, -161, 170.0, 75.5)
    for d in first["days"]:
        low, high = energy_range(first)
        assert low <= d["totals"]["energy_kcal"]["lower"] and d["totals"]["energy_kcal"]["upper"] <= high

    ok(dms("PUT", "/me/patient-info/sex", uid, json={"value": "male"}))
    second = gmp.plan(uid)
    assert energy_range(second) == expected_energy(uid, 5, 170.0, 75.5) != energy_range(first)

    heavy = ready_patient(targets=False, body=(170.0, 95.0))             # BMI 32.9: the protocol's band applies
    assert energy_range(gmp.plan(heavy)) == expected_energy(heavy, -161, 170.0, 95.0)

    put_targets(uid)                                                     # what the doctor enters wins
    assert gmp.plan(uid)["targets_used"]["daily"]["energy_kcal"]["maximum"] == TARGETS["daily"]["energy_kcal"]["maximum"]


def test_h2_missing_or_declined_information_gives_no_targets_and_no_plan(gmp, protocol, monkeypatch):
    uid = new_patient()
    put_info(uid, "allergies", allergic_to())
    put_info(uid, "dietary-restrictions", {"confirmed_none": True})
    today = datetime.now(timezone.utc).date().isoformat()
    steps = [("PUT", "/me/patient-info/sex", {"value": "declined"}),
             ("POST", "/me/patient-info/measurements", {"kind": "height", "value": 170, "unit": "cm", "measured_on": today}),
             ("POST", "/me/patient-info/measurements", {"kind": "weight", "value": 75.5, "unit": "kg", "measured_on": today})]
    for method, path, body in steps:
        assert dms(method, path, uid, json=body).status_code in (200, 201)
        assert "targets_missing" in reason_codes(gmp.refused(uid))       # nothing is assumed for what is missing
    ok(dms("PUT", "/me/patient-info/sex", uid, json={"value": "female"}))
    plan = gmp.plan(uid)

    from dms_ml.meal_plan import targets
    monkeypatch.delitem(targets.RELEASED_TARGET_PROTOCOLS, (protocol.protocol_id, protocol.version))
    assert gmp.refused(uid)["reasons"] and gmp.active(uid) == plan       # not released (as today): not used


def test_h3_a_replacement_keeps_the_calculated_targets_and_new_weight_counts_from_then_on(gmp, protocol):
    uid = ready_patient(targets=False)
    plan = gmp.plan(uid)
    path = f"/meal-plans/{plan['plan_id']}/replacements"
    offered = ok(gmp.post(f"{path}/options", uid, {"day_index": 1, "slot_id": "lunch"}))["alternatives"]
    chosen = next(a["assessment_id"] for a in offered if a["assessment_id"])
    new = ok(gmp.post(path, uid, {"request_id": "xb-calculated-1", "assessment_id": chosen}), 201)["plan"]
    assert new["targets_used"] == plan["targets_used"] and new["plan_id"] != plan["plan_id"]
    ok(dms("POST", "/me/patient-info/measurements", uid, json={
        "kind": "weight", "value": 68.0, "unit": "kg", "measured_on": datetime.now(timezone.utc).date().isoformat()}), 201)
    assert gmp.active(uid) == new                                        # an existing plan is never changed silently
    assert energy_range(gmp.plan(uid)) == expected_energy(uid, -161, 170.0, 68.0)


@pytest.mark.parametrize("days", [14, 30, 90])
def test_h4_every_longer_plan_is_complete_validated_and_read_back(gmp, days):
    uid = ready_patient()
    plan = gmp.use("wide").plan(uid, duration_days=days)
    assert [d["day_index"] for d in plan["days"]] == list(range(1, days + 1))
    dates = [datetime.fromisoformat(d["date"]).date() for d in plan["days"]]
    assert dates == [dates[0] + timedelta(days=n) for n in range(days)]
    assert {tuple(sorted(s["slot_id"] for s in d["slots"])) for d in plan["days"]} == \
        {("breakfast", "dinner", "lunch", "snack_1")}
    names = [{s["meal"]["template"]["template_id"] for s in d["slots"]} for d in plan["days"]]
    for start in range(days - 6):                                        # the variety rule in every week
        week = [s["meal"]["template"]["template_id"] for d in plan["days"][start:start + 7] for s in d["slots"]]
        assert max(week.count(t) for t in set(week)) <= 7
    assert len(set.union(*names)) > 4
    assert gmp.active(uid) == plan == ok(gmp.get(f"/meal-plans/{plan['plan_id']}", uid))["plan"]


def test_h5_a_restricted_patient_receives_a_plan_of_foods_confirmed_for_the_restriction(gmp):
    uid = ready_patient()
    put_info(uid, "dietary-restrictions", {"restrictions": [{"code": "vegetarian", "kind": "preference"}]})
    assert bundle(uid).dietary_restrictions.items == ("vegetarian",)
    assert gmp.refused(uid)["reasons"]                                   # a release without such data: refused
    plan = gmp.use("wide").plan(uid)
    assert {VEGETARIAN.get(f, {}).get("vegetarian") for f in foods(plan)} == {"compatible"}     # never "unknown"
    path = f"/meal-plans/{plan['plan_id']}/replacements"
    offered = ok(gmp.post(f"{path}/options", uid, {"day_index": 1, "slot_id": "dinner"}))["alternatives"]
    chosen = next(a["assessment_id"] for a in offered if a["assessment_id"])
    new = ok(gmp.post(path, uid, {"request_id": "xb-vegetarian-1", "assessment_id": chosen}), 201)["plan"]
    assert {VEGETARIAN.get(f, {}).get("vegetarian") for f in foods(new)} == {"compatible"}

    put_info(uid, "dietary-restrictions", {"restrictions": [{"code": "vegan", "kind": "preference"}]})
    assert gmp.refused(uid)["reasons"] and gmp.active(uid) == new        # no food is confirmed for this one


def test_h6_approved_protein_and_fat_rules_reach_the_plan_through_the_protocol_file(gmp, tmp_path, monkeypatch):
    """The whole path of decision D4 with SYNTHETIC values: settings -> build tool -> pinned file -> stored plan."""
    import importlib.util
    import dms_ml
    from dms_ml.meal_plan import targets
    tool = Path(dms_ml.__file__).resolve().parents[1] / "scripts" / "build_target_protocol.py"
    spec = importlib.util.spec_from_file_location("build_target_protocol", tool)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    settings, out = tmp_path / "settings.json", tmp_path / "protocol.json"
    settings.write_text(json.dumps({
        "protocol_id": "synthetic-macros", "version": "1.0.0", "released_by": "synthetic-release-owner",
        "released_at": "2026-12-28T00:00:00Z", "source": "SYNTHETIC integration-test values",
        "bmr_equation": "mifflin_st_jeor_1990", "activity_factor": 1.2, "bmi_bands": [],
        "carbohydrate": {"percent_of_energy": 45.0}, "tolerance_percent": 40.0,
        "protein": {"grams_per_kg_body_weight": 1.0, "limit": "minimum", "applies_to": "day"},
        "fat": {"percent_of_energy": 35.0, "limit": "maximum", "applies_to": "day"},
        "slot_distribution": {"breakfast": 0.3, "lunch": 0.35, "dinner": 0.35}, "min_age_years": 18, "max_age_years": 100}))
    assert build.main([str(settings), str(out)]) == 0
    sha = build.TargetProtocol.model_validate_json(out.read_text(encoding="utf-8")).sha256
    gmp.setenv("DMS_GMP_TARGET_PROTOCOL_PATH", str(out))
    gmp.setenv("DMS_GMP_TARGET_PROTOCOL_SHA256", sha)
    gmp.use("wide")
    uid = ready_patient(targets=False)
    assert gmp.refused(uid)["reasons"]                                   # the file alone is not enough
    monkeypatch.setitem(targets.RELEASED_TARGET_PROTOCOLS, ("synthetic-macros", "1.0.0"), sha)

    plan = gmp.plan(uid)
    daily = plan["targets_used"]["daily"]
    low, high = energy_range(plan)
    assert plan["targets_used"]["provenance"]["source_reference"] == f"sha256:{sha}"        # the exact protocol
    assert daily["protein_g"]["minimum"] == 75.5                         # 1.0 g x the 75.5 kg entered in DMS
    assert daily["fat_g"]["maximum"] == pytest.approx((low + high) / 2 * 0.35 / 9, abs=0.1)

    def holds(p):
        return all(d["totals"]["protein_g"]["lower"] >= daily["protein_g"]["minimum"] and
                   d["totals"]["fat_g"]["upper"] <= daily["fat_g"]["maximum"] for d in p["days"])
    assert holds(plan) and gmp.active(uid) == plan
    path = f"/meal-plans/{plan['plan_id']}/replacements"
    offered = ok(gmp.post(f"{path}/options", uid, {"day_index": 1, "slot_id": "lunch"}))["alternatives"]
    chosen = next(a["assessment_id"] for a in offered if a["assessment_id"])
    new = ok(gmp.post(path, uid, {"request_id": "xb-macros-1", "assessment_id": chosen}), 201)["plan"]
    assert new["targets_used"] == plan["targets_used"] and holds(new)
