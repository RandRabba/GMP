"""The pinned release inputs of the meal-plan engine: the ONE place where a release file is verified and loaded.

Used by the running service (orchestrator.production_engine_config) and by the start-up check (preflight), so both
always give the same answer about the same file.

SHA-256 definition: the CONTENT hash calculated by the ML library (dms_ml.meal_plan.contracts.sha256_of), i.e. the
hash of the validated object as canonical JSON (sorted keys, no whitespace, UTF-8). It is the value printed by
ML/scripts/build_release.py and listed in the library's release registries. It is NOT the hash of the file's bytes
(sha256sum): line endings and indentation do not matter, any change of the content does. The object returned here is
the object that was hashed. No hash is calculated in this module.

Every file is parsed by the ML library's strict parser (dms_ml.meal_plan.catalogue.strict_json): a duplicate key would
otherwise be dropped silently, so the file a reviewer reads could differ from the content that is hashed and used.
"""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

from .library import ml

PINNED = {   # name: (path variable, SHA-256 variable)
    "catalogue": ("DMS_GMP_CATALOGUE_PATH", "DMS_GMP_CATALOGUE_SHA256"),
    "template_registry": ("DMS_GMP_TEMPLATE_REGISTRY_PATH", "DMS_GMP_TEMPLATE_REGISTRY_SHA256"),
    "policy": ("DMS_GMP_POLICY_PATH", "DMS_GMP_POLICY_SHA256"),
    "category_rules": ("DMS_GMP_CATEGORY_RULES_PATH", "DMS_GMP_CATEGORY_RULES_SHA256"),
    "target_protocol": ("DMS_GMP_TARGET_PROTOCOL_PATH", "DMS_GMP_TARGET_PROTOCOL_SHA256"),
}
_HEX64 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class PinnedInput:
    status: str                    # not_pinned | invalid | not_registered | ok
    value: object | None = None    # the verified object; only when status is "ok"
    problem: str | None = None     # for the operator: variable names only, never values or file content


def _load(name: str, path: str, sha: str):
    """-> (object, is it registered for production). ValueError / OSError when it cannot be used."""
    lib = ml()
    if name == "catalogue":
        obj = lib.catalogue.load_catalogue(path, expected_sha256=sha)
        return obj, lib.catalogue.is_production_catalogue(obj)
    model, registered = {
        "template_registry": (lib.templates.TemplateRegistry, lib.templates.is_production_registry),
        "policy": (lib.policy.GenerationPolicy, lib.policy.is_production_policy),
        "category_rules": (lib.category_rules.CategoryRuleSet, lib.category_rules.is_production_category_rules),
        "target_protocol": (lib.target_protocol.TargetProtocol, lib.target_protocol.is_released_protocol),
    }[name]
    with open(path, "rb") as f:
        obj = model.model_validate(lib.catalogue.strict_json(f.read()))
    if obj.sha256 != sha:
        raise ValueError("the content does not match the pinned SHA-256")
    return obj, registered(obj)


def load_pinned(name: str, env: Mapping[str, str]) -> PinnedInput:
    """Verify and load one pinned input. It is usable (status "ok") only when the file parses as its contract, its
    content hash equals the pinned value AND the ML library's release registry lists exactly this version and hash.
    LibraryUnavailable when the ML library cannot be imported."""
    path_var, sha_var = PINNED[name]
    path, sha = env.get(path_var) or "", env.get(sha_var) or ""
    if not path and not sha:
        return PinnedInput("not_pinned")
    if not (path and sha):
        return PinnedInput("invalid", problem=f"{path_var} and {sha_var} must be set together")
    if not _HEX64.fullmatch(sha):
        return PinnedInput("invalid", problem=f"{sha_var} is not a SHA-256 (64 lowercase hex characters)")
    if not os.path.isfile(path):
        return PinnedInput("invalid", problem=f"{path_var} names a file that does not exist")
    try:
        obj, registered = _load(name, path, sha)
    except (OSError, ValueError):       # no detail: a wrong path could name a secret file
        return PinnedInput("invalid", problem=f"{path_var}: the file is not a valid {name.replace('_', ' ')}, or its "
                                              f"content does not match {sha_var} (the content hash printed by "
                                              f"{'build_target_protocol' if name == 'target_protocol' else 'build_release'}"
                                              ".py, not a hash of the file)")
    if not registered:
        return PinnedInput("not_registered", problem=f"{path_var}: the content matches {sha_var}, but this version is "
                                                     "not in the ML library's release registry; it is never used")
    return PinnedInput("ok", value=obj)
