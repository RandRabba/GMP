"""Foods a patient likes or dislikes. OFF unless DMS_GMP_FOOD_PREFERENCES=on.

Preferences are part of this version (decision D8 = (a), 30 December 2026). The switch stays off until the app has the
screen and a catalogue is released (DEPLOYMENT.md, section 2). While it is off the routes answer 404, nothing is stored and every plan is made exactly as before.

What a preference can do: it orders the NEW meals GMP may use anyway (dms_ml.meal_plan.builder) and the meals GMP
suggests as a replacement. What it cannot do: admit a food a safety rule excludes, remove a permitted meal, change an
amount or a target, or refuse a plan. An allergy is never entered here.

Only foods of the pinned, released catalogue can be chosen, so nothing can be entered before a catalogue is released.
"""
from __future__ import annotations

import os
from datetime import datetime

from pydantic import ValidationError

from ...store import Store
from . import plan_store
from .library import ml

ENV = "DMS_GMP_FOOD_PREFERENCES"


class PreferencesInvalid(ValueError):
    """The patient's choice cannot be stored (the message is safe to show)."""


def parse(raw: str | None) -> bool:
    """Only "on" and "off" are accepted; unset or empty = off."""
    value = (raw or "").strip().lower()
    if value not in ("", "on", "off"):
        raise ValueError(f"{ENV} must be 'on' or 'off'")
    return value == "on"


def enabled() -> bool:
    return parse(os.environ.get(ENV))


def load(store: Store, uid: str):
    """The patient's FoodPreferences, or None when nothing is stored."""
    doc = store.get(plan_store.PREFERENCES, uid)
    if doc is None:
        return None
    if doc.get("patient_id") != uid:
        raise plan_store.PlanUnreadable("the stored food preferences belong to another patient")
    try:
        return ml().contracts.FoodPreferences(liked=doc["liked"], disliked=doc["disliked"])
    except (ValidationError, KeyError):
        raise plan_store.PlanUnreadable("the stored food preferences cannot be read") from None


def save(store: Store, uid: str, liked: list[str], disliked: list[str], catalogue, now: datetime):
    """Replace the patient's preferences; two empty lists delete them. -> FoodPreferences | None"""
    if not liked and not disliked:
        store.delete(plan_store.PREFERENCES, uid)
        return None
    unknown = sorted((set(liked) | set(disliked)) - {f["food_ref"] for f in choices(catalogue)})
    if unknown:
        raise PreferencesInvalid("only foods of the current food list can be chosen")
    if set(liked) & set(disliked):
        raise PreferencesInvalid("a food is either liked or disliked")
    chosen = ml().contracts.FoodPreferences(liked=sorted(set(liked)), disliked=sorted(set(disliked)))
    store.set(plan_store.PREFERENCES, uid, {"patient_id": uid, "liked": list(chosen.liked),
                                            "disliked": list(chosen.disliked), "updated_at": now.isoformat()})
    return chosen


def choices(catalogue) -> list[dict]:
    """The foods a patient can choose from: usable foods of the pinned catalogue (none without a release)."""
    if catalogue is None:
        return []
    return [{"food_ref": ref, "name_en": catalogue.food(ref).name_en, "name_ar": catalogue.food(ref).name_ar}
            for ref in catalogue.usable_refs()]


def shown(chosen, foods: list[dict]) -> dict:
    """What the patient reads: only foods of the current list, so the answer can be changed and sent back. A food that
    left the list is not named (it has no effect on a plan either); it is forgotten when the patient saves again."""
    refs = {f["food_ref"] for f in foods}
    return {k: [x for x in getattr(chosen, k) if x in refs] if chosen else [] for k in ("liked", "disliked")}


def apply(store: Store, bundle):
    """The bundle GMP plans with. The preferences are GMP's own data: a value delivered with the patient data is never
    used, and with the feature off the bundle carries none."""
    wanted = load(store, bundle.patient_id) if enabled() else None
    if bundle.food_preferences == wanted:
        return bundle
    return bundle.model_copy(update={"food_preferences": wanted})
