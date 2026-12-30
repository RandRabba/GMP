#!/usr/bin/env python3
"""Turn approved target values (decision D4) into the protocol file that the GMP Backend reads.

    python scripts/build_target_protocol.py <settings.json> <new output file>

Refuses (exit 1) and lists every value that is missing or invalid; nothing is filled in. On success it writes a NEW file
(never overwritten) and prints the release-registry line and the two GMP Backend environment variables. The protocol
is used only after that line has been added to targets.RELEASED_TARGET_PROTOCOLS: this script changes nothing itself.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pydantic import ValidationError  # noqa: E402

from dms_ml.meal_plan.catalogue import strict_json  # noqa: E402
from dms_ml.meal_plan.contracts import TEST_PREFIX, setting_problems  # noqa: E402
from dms_ml.meal_plan.target_protocol import TargetProtocol  # noqa: E402

DECIDED = ("protocol_id", "version", "released_by", "released_at", "source", "bmr_equation", "activity_factor", "bmi_bands",
           "carbohydrate", "protein", "fat", "slot_distribution", "tolerance_percent", "min_age_years", "max_age_years")
CARBOHYDRATE = ("percent_of_energy", "grams_per_day")


def protocol_from(settings: dict) -> tuple[TargetProtocol | None, list[str]]:
    """-> (protocol, []) or (None, every problem found)."""
    raw = {k: v for k, v in settings.items() if not k.startswith("_")}
    problems = [f"{k} is not decided" for k in DECIDED if raw.get(k) in (None, "")]
    problems += [f"{k} is not a known setting" for k in raw if k not in DECIDED]
    carbohydrate = raw.pop("carbohydrate", None)
    if carbohydrate not in (None, ""):
        if not isinstance(carbohydrate, dict) or len(carbohydrate) != 1 or set(carbohydrate) - set(CARBOHYDRATE):
            problems.append("carbohydrate needs exactly one of " + " / ".join(CARBOHYDRATE))
        else:
            (kind, value), = carbohydrate.items()
            if value is None:
                problems.append(f"carbohydrate.{kind} is not decided")
            raw[f"carbohydrate_{kind}"] = value
    for k in ("protein", "fat"):
        if raw.get(k) == "not_targeted":
            raw[k] = None                                # an explicit decision, unlike a missing value
    slots = raw.get("slot_distribution")
    if isinstance(slots, dict) and all(isinstance(v, (int, float)) for v in slots.values()) and \
            abs(sum(slots.values()) - 1) > 0.001:
        problems.append(f"slot_distribution adds up to {sum(slots.values()):g}, not 1")
    if str(raw.get("protocol_id") or "").startswith(TEST_PREFIX):
        problems.append(f"protocol_id starts with {TEST_PREFIX!r}, which is reserved for tests")
    if problems:
        return None, problems
    try:
        protocol = TargetProtocol.model_validate(raw)
        if protocol.released_at > datetime.now(timezone.utc) + timedelta(days=1):
            return None, ["released_at is in the future"]
        return protocol, []
    except ValidationError as exc:
        return None, setting_problems(exc)


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = Path(argv[1])
    try:
        settings = strict_json(Path(argv[0]).read_bytes())
    except (OSError, ValueError) as exc:
        print(json.dumps({"refused": [f"the settings cannot be read: {exc}"]}, indent=1))
        return 1
    if not isinstance(settings, dict):
        print(json.dumps({"refused": ["the settings are not a JSON object"]}, indent=1))
        return 1
    protocol, problems = protocol_from(settings)
    if not problems and out.exists():
        problems = ["the output file exists; a protocol is never overwritten"]
    if problems:
        print(json.dumps({"refused": problems}, indent=1))
        return 1
    out.write_text(protocol.model_dump_json(indent=1), encoding="utf-8")
    print(json.dumps({
        "written": str(out),
        "not_targeted": [k for k in ("protein", "fat") if getattr(protocol, k) is None],
        "registry_line": {"targets.RELEASED_TARGET_PROTOCOLS": [[protocol.protocol_id, protocol.version], protocol.sha256]},
        "backend_environment": {"DMS_GMP_TARGET_PROTOCOL_PATH": str(out),
                                "DMS_GMP_TARGET_PROTOCOL_SHA256": protocol.sha256}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
