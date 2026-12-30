"""One SHA-256 definition from the release builder to the start-up check and the engine (release_inputs.py).

The release files are written by the REAL command (ML/scripts/build_release.py) from SYNTHETIC settings into a
temporary folder, and checked through the REAL preflight and the REAL production loader. The release registries are
patched for one test at a time: nothing is approved or released here.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import dms_ml  # noqa: E402
from dms_ml.meal_plan import catalogue as catmod  # noqa: E402
from dms_ml.meal_plan import category_rules as rulemod  # noqa: E402
from dms_ml.meal_plan import policy as polmod  # noqa: E402
from dms_ml.meal_plan import targets as targetmod  # noqa: E402
from dms_ml.meal_plan import templates as tplmod  # noqa: E402
from dms_ml.meal_plan.contracts import canonical_json, sha256_of  # noqa: E402
from dms_ml.meal_plan.target_protocol import TargetProtocol  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.gmp.meal_plans import orchestrator, preflight  # noqa: E402
from app.gmp.meal_plans.library import LibraryUnavailable  # noqa: E402
from app.gmp.meal_plans.release_inputs import PINNED  # noqa: E402
from app.main import app  # noqa: E402

ML_ROOT = Path(dms_ml.__file__).resolve().parents[1]
ENGINE_FIELD = {"catalogue": "catalogue", "template_registry": "registry", "policy": "policy",
                "category_rules": "category_rules", "target_protocol": "target_protocol"}
REQUIRED = ("catalogue", "template_registry", "policy")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The output of the official release command, run as an operator runs it."""
    sys.path.insert(0, str(ML_ROOT / "tests"))
    import test_release as rel_tests                 # the ML repository's SYNTHETIC release settings
    d = tmp_path_factory.mktemp("release")
    (d / "settings.json").write_text(rel_tests.settings().model_dump_json(), encoding="utf-8")
    run = subprocess.run([sys.executable, str(ML_ROOT / "scripts" / "build_release.py"), str(d / "settings.json"),
                          str(d / "rel")], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0, run.stdout + run.stderr
    return json.loads(run.stdout)


@pytest.fixture
def release(built, tmp_path, monkeypatch):
    """Private copies of the built files, the builder's environment values, and a TEST-ONLY registration."""
    for pair in PINNED.values():
        for var in pair:
            monkeypatch.delenv(var, raising=False)
    env = dict(built["backend_environment"])
    for name in REQUIRED:
        path_var = PINNED[name][0]
        copy = tmp_path / Path(env[path_var]).name
        copy.write_bytes(Path(env[path_var]).read_bytes())
        env[path_var] = str(copy)
    for var, value in env.items():
        monkeypatch.setenv(var, value)
    for key, registry in (("catalogue.PRODUCTION_CATALOGUES", catmod.PRODUCTION_CATALOGUES),
                          ("templates.PRODUCTION_TEMPLATE_REGISTRIES", tplmod.PRODUCTION_TEMPLATE_REGISTRIES),
                          ("policy.PRODUCTION_POLICIES", polmod.PRODUCTION_POLICIES)):
        ident, pin = built["registry_lines"][key]
        monkeypatch.setitem(registry, ident, tuple(pin))
    return env


def verdicts() -> dict[str, str]:
    """The preflight's answer per input, after asserting that the engine gives the same answer for every input."""
    rep = preflight.check(production=False)
    engine = orchestrator.production_engine_config()
    for name, field in ENGINE_FIELD.items():
        assert (rep["activation"][name] == "pinned and registered") == (getattr(engine, field) is not None), name
    bad = [n for n, v in rep["activation"].items() if v not in ("pinned and registered", "not pinned")]
    assert rep["ok"] == (not bad), rep["errors"]
    return rep["activation"]


def file_of(name) -> Path:
    return Path(os.environ[PINNED[name][0]])


def edit(name, change):
    data = json.loads(file_of(name).read_text(encoding="utf-8"))
    change(data)
    file_of(name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


CHANGES = {
    "catalogue": lambda d: next(iter(d["foods"].values())).update(name_en="Another food"),
    "template_registry": lambda d: d["templates"][0]["components"][0].update(
        reference_amount=d["templates"][0]["components"][0]["reference_amount"] + 1),
    "policy": lambda d: d["portion"].update(max_scale=d["portion"]["max_scale"] + 0.1),
}


# ------------------------------------------------------------------------------------------------ accepted
def test_the_unchanged_official_release_is_accepted_by_preflight_and_engine(release):
    got = verdicts()
    assert {n: got[n] for n in REQUIRED} == dict.fromkeys(REQUIRED, "pinned and registered")
    engine = orchestrator.production_engine_config()
    for name in REQUIRED:                         # what the engine uses is exactly what the builder hashed
        assert getattr(engine, ENGINE_FIELD[name]).sha256 == release[PINNED[name][1]]
    assert TestClient(app).get("/gmp/health").json()["production_inputs_ready"] is True


def test_the_builder_is_deterministic(built, tmp_path):
    out = Path(built["written"])
    run = subprocess.run([sys.executable, str(ML_ROOT / "scripts" / "build_release.py"),
                          str(out.parent / "settings.json"), str(tmp_path / "again")],
                         capture_output=True, text=True, timeout=120)
    again = json.loads(run.stdout)
    assert again["registry_lines"] == built["registry_lines"]
    for name in ("catalogue.json", "templates.json", "policy.json"):
        assert (tmp_path / "again" / name).read_bytes() == (out / name).read_bytes()


@pytest.mark.parametrize("name", REQUIRED)
def test_formatting_key_order_and_line_endings_do_not_change_the_result(release, name):
    data = json.loads(file_of(name).read_text(encoding="utf-8"))
    reverse = lambda o: ({k: reverse(o[k]) for k in reversed(o)} if isinstance(o, dict) else        # noqa: E731
                         [reverse(v) for v in o] if isinstance(o, list) else o)
    before = file_of(name).read_bytes()
    text = json.dumps(reverse(data), indent=4, ensure_ascii=True).replace("\n", "\r\n")
    file_of(name).write_bytes(text.encode("utf-8"))
    assert file_of(name).read_bytes() != before
    assert verdicts()[name] == "pinned and registered"


def test_canonical_json_is_the_same_for_equal_unicode_and_sorted_keys():
    assert canonical_json({"b": 1.5, "a": "خبز"}) == '{"a":"خبز","b":1.5}'
    assert sha256_of(json.loads('{"a": "\\u062e\\u0628\\u0632", "b": 1.50}')) == sha256_of({"b": 1.5, "a": "خبز"})


# ------------------------------------------------------------------------------------------------ rejected
@pytest.mark.parametrize("name", REQUIRED)
def test_changed_content_is_rejected_even_if_the_file_still_parses(release, name):
    edit(name, CHANGES[name])
    assert verdicts()[name] == "invalid"
    assert TestClient(app).get("/gmp/health").json()["production_inputs_ready"] is False


@pytest.mark.parametrize("name", REQUIRED)
def test_changed_content_with_its_own_new_hash_is_still_not_registered(release, monkeypatch, name):
    edit(name, CHANGES[name])
    model = {"catalogue": catmod.FoodCatalogue, "template_registry": tplmod.TemplateRegistry,
             "policy": polmod.GenerationPolicy}[name]
    new = model.model_validate_json(file_of(name).read_text(encoding="utf-8")).sha256
    assert new != release[PINNED[name][1]]                      # protected content changes the hash
    monkeypatch.setenv(PINNED[name][1], new)
    assert verdicts()[name] == "not registered"


@pytest.mark.parametrize("name", REQUIRED)
def test_a_missing_file_is_rejected(release, name):
    file_of(name).unlink()
    assert verdicts()[name] == "invalid"


@pytest.mark.parametrize("name", REQUIRED)
@pytest.mark.parametrize("wrong", ["zeros", "file_bytes", "uppercase", "newline", "text", "unset"])
def test_a_wrong_sha256_is_rejected(release, monkeypatch, name, wrong):
    good = release[PINNED[name][1]]
    value = {"zeros": "0" * 64, "file_bytes": hashlib.sha256(file_of(name).read_bytes()).hexdigest(),
             "uppercase": good.upper(), "newline": good + "\n", "text": "abc", "unset": ""}[wrong]
    monkeypatch.setenv(PINNED[name][1], value)
    assert verdicts()[name] == "invalid"


@pytest.mark.parametrize("name", REQUIRED)
@pytest.mark.parametrize("content", [b"", b"{", b"[]", b"{}", b"\xff\xfe\x00", b"SECRET-CONTENT"])
def test_a_malformed_file_is_rejected_without_printing_its_content(release, name, content):
    file_of(name).write_bytes(content)
    assert verdicts()[name] == "invalid"
    assert "SECRET-CONTENT" not in json.dumps(preflight.check(production=False))


@pytest.mark.parametrize("name", REQUIRED)
def test_an_unknown_field_is_rejected(release, name):
    edit(name, lambda d: d.update(unexpected=True))
    assert verdicts()[name] == "invalid"


def test_a_correct_hash_without_registration_is_rejected_for_every_input(release, monkeypatch):
    for registry in (catmod.PRODUCTION_CATALOGUES, tplmod.PRODUCTION_TEMPLATE_REGISTRIES, polmod.PRODUCTION_POLICIES):
        for key in list(registry):
            monkeypatch.delitem(registry, key)
    got = verdicts()
    assert {n: got[n] for n in REQUIRED} == dict.fromkeys(REQUIRED, "not registered")
    assert any("release registry" in e for e in preflight.check(production=False)["errors"])


def test_the_repository_itself_registers_nothing():
    code = ("from dms_ml.meal_plan import catalogue as c, templates as t, policy as p, category_rules as r, targets as g;"
            "assert not (c.PRODUCTION_CATALOGUES or t.PRODUCTION_TEMPLATE_REGISTRIES or p.PRODUCTION_POLICIES or "
            "r.PRODUCTION_CATEGORY_RULE_SETS or g.RELEASED_TARGET_PROTOCOLS)")
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60,
                   env={**os.environ, "PYTHONPATH": os.pathsep.join([str(ML_ROOT), os.environ.get("PYTHONPATH", "")])})


# ----------------------------------------------------------------------- the optional inputs use the same check
def test_the_optional_inputs_follow_the_same_rules(release, tmp_path, monkeypatch):
    now = datetime(2026, 12, 28, tzinfo=timezone.utc)
    rules = rulemod.CategoryRuleSet(rule_set_id="test-rules", version="1.0.0", data_use="production",
                                    approval=polmod.PolicyApproval(status="approved", approved_by="synthetic-approver",
                                                                   approved_at=now, reference="TEST-ONLY record"))
    protocol = TargetProtocol(protocol_id="synthetic-protocol", version="1.0.0", released_by="synthetic-owner", released_at=now,
                              source="SYNTHETIC test values", bmr_equation="mifflin_st_jeor_1990", activity_factor=1.5,
                              bmi_bands=(), carbohydrate_percent_of_energy=45, tolerance_percent=20, min_age_years=18,
                              max_age_years=80, slot_distribution={"breakfast": .3, "lunch": .4, "dinner": .3})
    for name, obj in (("category_rules", rules), ("target_protocol", protocol)):
        path = tmp_path / f"{name}.json"
        path.write_text(obj.model_dump_json(indent=1), encoding="utf-8")
        monkeypatch.setenv(PINNED[name][0], str(path))
        monkeypatch.setenv(PINNED[name][1], obj.sha256)
        assert verdicts()[name] == "not registered"
    monkeypatch.setitem(rulemod.PRODUCTION_CATEGORY_RULE_SETS, "test-rules", ("1.0.0", rules.sha256))
    monkeypatch.setitem(targetmod.RELEASED_TARGET_PROTOCOLS, ("synthetic-protocol", "1.0.0"), protocol.sha256)
    assert set(verdicts().values()) == {"pinned and registered"}
    edit("target_protocol", lambda d: d.update(activity_factor=1.6))
    assert verdicts()["target_protocol"] == "invalid"


def test_without_the_ml_library_a_pinned_input_is_an_error_never_a_pass(release, monkeypatch):
    def missing(*_):
        raise LibraryUnavailable("not installed")
    monkeypatch.setattr(preflight, "load_pinned", missing)
    rep = preflight.check(production=False)
    assert not rep["ok"] and set(rep["activation"].values()) == {"not verified"}
