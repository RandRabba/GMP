"""Strict JSON for all five pinned release inputs, through the REAL preflight and the REAL production loader.

Every bad file below still holds the correct released content for a lenient parser (the wrong value comes first, the
right one last), so the content hash would match and only the parser can refuse it. Synthetic files, TEST-ONLY
registrations (fixture ``release`` of test_gmp_release_integrity.py); nothing is approved or released here.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from dms_ml.meal_plan import category_rules as rulemod  # noqa: E402
from dms_ml.meal_plan import policy as polmod  # noqa: E402
from dms_ml.meal_plan import targets as targetmod  # noqa: E402
from dms_ml.meal_plan.target_protocol import TargetProtocol  # noqa: E402

from app.gmp.meal_plans import preflight  # noqa: E402
from app.gmp.meal_plans.release_inputs import PINNED  # noqa: E402
from test_gmp_release_integrity import built, file_of, release, verdicts  # noqa: E402,F401

ALL = tuple(PINNED)
OK = "pinned and registered"
HIDDEN = "HIDDEN-VALUE"


@pytest.fixture
def five(release, tmp_path, monkeypatch):          # noqa: F811
    """All five inputs pinned, registered and accepted."""
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    rules = rulemod.CategoryRuleSet(
        rule_set_id="test-rules", version="1.0.0", data_use="production",
        approval=polmod.PolicyApproval(status="approved", approved_by="synthetic-approver", approved_at=now,
                                       reference="TEST-ONLY record"),
        rules=({"rule_id": "CCR-TEST-1", "slot_category": "lunch", "meal_category": "dinner", "decision": "permitted",
                "reason": "SYNTHETIC rule for a test"},))
    protocol = TargetProtocol(protocol_id="synthetic-protocol", version="1.0.0", released_by="synthetic-owner",
                              released_at=now, source="SYNTHETIC test values", bmr_equation="mifflin_st_jeor_1990",
                              activity_factor=1.5, bmi_bands=(), carbohydrate_percent_of_energy=45,
                              tolerance_percent=20, min_age_years=18, max_age_years=80,
                              slot_distribution={"breakfast": .3, "lunch": .4, "dinner": .3})
    for name, obj in (("category_rules", rules), ("target_protocol", protocol)):
        path = tmp_path / f"{name}.json"
        path.write_text(obj.model_dump_json(indent=1), encoding="utf-8")
        monkeypatch.setenv(PINNED[name][0], str(path))
        monkeypatch.setenv(PINNED[name][1], obj.sha256)
    monkeypatch.setitem(rulemod.PRODUCTION_CATEGORY_RULE_SETS, "test-rules", ("1.0.0", rules.sha256))
    monkeypatch.setitem(targetmod.RELEASED_TARGET_PROTOCOLS, ("synthetic-protocol", "1.0.0"), protocol.sha256)
    assert set(verdicts().values()) == {OK}


def first_objects(doc):
    """One non-empty JSON object per nesting level (level 0 = the document)."""
    found, level = [], [doc]
    while level:
        obj = next((o for o in level if isinstance(o, dict) and o), None)
        if obj is not None:
            found.append(obj)
        level = [c for o in level for c in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else ())]
    return found


def dump(node, target, member):
    """JSON text of ``node`` with the raw text ``member`` as the FIRST member of the object ``target``."""
    if isinstance(node, dict):
        members = [f"{json.dumps(k)}:{dump(v, target, member)}" for k, v in node.items()]
        return "{" + ",".join(([member] if node is target else []) + members) + "}"
    if isinstance(node, list):
        return "[" + ",".join(dump(v, target, member) for v in node) + "]"
    return json.dumps(node)


def write(name, text):
    file_of(name).write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))


def assert_only_this_one_is_refused(name):
    got = verdicts()                               # also asserts that preflight and engine agree on all five
    assert got == {**dict.fromkeys(ALL, OK), name: "invalid"}
    assert HIDDEN not in json.dumps(preflight.check(production=False))      # file content is never printed


@pytest.mark.parametrize("name", ALL)
@pytest.mark.parametrize("spelling", ["same", "escaped", "padded"])
def test_a_duplicate_key_is_refused_at_every_nesting_level(five, name, spelling):
    doc = json.loads(file_of(name).read_text(encoding="utf-8"))
    levels = first_objects(doc)
    assert len(levels) >= 2                        # top level and nested
    for obj in levels:
        key = next(iter(obj))
        raw = {"same": json.dumps(key), "escaped": f'"\\u{ord(key[0]):04x}{key[1:]}"',
               "padded": json.dumps(key + " ")}[spelling]
        text = dump(doc, obj, f'{raw}:"{HIDDEN}"')
        if spelling != "padded":
            assert json.loads(text) == doc         # a lenient parser would see the unchanged released content
        write(name, text)
        assert_only_this_one_is_refused(name)
    write(name, dump(doc, None, ""))               # the same writer without the duplicate: accepted
    assert verdicts()[name] == OK


def test_a_hidden_second_condition_rule_cannot_replace_the_visible_one(five, monkeypatch):
    """"x" and "x " are one key for the contract: the later rule would silently win."""
    doc = json.loads(file_of("policy").read_text(encoding="utf-8"))
    doc["condition_rules"] = {"synthetic_condition": "no_dietary_rule_needed"}
    changed = polmod.GenerationPolicy.model_validate(doc)
    monkeypatch.setitem(polmod.PRODUCTION_POLICIES, changed.policy_id, (changed.version, changed.sha256))
    monkeypatch.setenv(PINNED["policy"][1], changed.sha256)
    write("policy", json.dumps(doc))
    assert verdicts()["policy"] == OK
    doc["condition_rules"] = {"synthetic_condition": "block", "synthetic_condition ": "no_dietary_rule_needed"}
    write("policy", json.dumps(doc))
    assert_only_this_one_is_refused("policy")


@pytest.mark.parametrize("name", ALL)
@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_a_non_finite_number_is_refused(five, name, constant):
    text = file_of(name).read_text(encoding="utf-8")
    doc = json.loads(text)
    write(name, dump(doc, doc, f'"unexpected":{constant}'))
    assert_only_this_one_is_refused(name)


@pytest.mark.parametrize("name", ALL)
@pytest.mark.parametrize("case", ["bad_utf8", "bom", "utf16", "truncated", "trailing_text", "trailing_comma", "empty",
                                  "too_deep"])
def test_malformed_or_wrongly_encoded_files_are_refused(five, name, case):
    raw = file_of(name).read_bytes()
    write(name, {"bad_utf8": raw.replace(b'"1.0.0"', b'"1.0.0\xff"', 1), "bom": b"\xef\xbb\xbf" + raw,
                 "utf16": raw.decode("utf-8").encode("utf-16"), "truncated": raw[:-2], "trailing_text": raw + b"{}",
                 "trailing_comma": raw.rstrip()[:-1] + b",}", "empty": b"", "too_deep": b"[" * 200_000}[case])
    assert_only_this_one_is_refused(name)


@pytest.mark.parametrize("name", ALL)
def test_layout_changes_nothing_but_the_hash_and_the_registry_still_decide(five, monkeypatch, name):
    doc = json.loads(file_of(name).read_text(encoding="utf-8"))
    write(name, json.dumps(doc, indent=3, sort_keys=True).replace("\n", "\r\n"))
    assert verdicts()[name] == OK
    good = os.environ[PINNED[name][1]]
    monkeypatch.setenv(PINNED[name][1], "0" * 64)
    assert_only_this_one_is_refused(name)
    monkeypatch.setenv(PINNED[name][1], good)
    from dms_ml.meal_plan import catalogue, templates
    monkeypatch.setattr(*{"catalogue": (catalogue, "PRODUCTION_CATALOGUES"),
                          "template_registry": (templates, "PRODUCTION_TEMPLATE_REGISTRIES"),
                          "policy": (polmod, "PRODUCTION_POLICIES"),
                          "category_rules": (rulemod, "PRODUCTION_CATEGORY_RULE_SETS"),
                          "target_protocol": (targetmod, "RELEASED_TARGET_PROTOCOLS")}[name], {})
    assert verdicts() == {**dict.fromkeys(ALL, OK), name: "not registered"}
