"""Logical backup and VERIFIED restore of the GMP collections (operations tool; works with SqliteStore and
FirestoreStore through the Store protocol).

    python -m app.gmp.meal_plans.backup export <file.jsonl>         every GMP document, one JSON line each
    python -m app.gmp.meal_plans.backup verify <file.jsonl>          checks the file's own integrity record
    python -m app.gmp.meal_plans.backup check <file.jsonl>           dry run: what a restore would do here (writes nothing)
    python -m app.gmp.meal_plans.backup restore <file.jsonl>         creates missing documents; NEVER overwrites
    python -m app.gmp.meal_plans.backup rotate <folder> <keep>       for a scheduler: a new dated, verified backup; then
                                                                     only the newest <keep> dated backups are kept

File format (JSON lines): a header {"kind": "gmp_backup", "version": 1, "created_at", "collections": {...counts}},
one line per document {"collection", "id", "data", "sha256"}, and a trailer {"kind": "end", "documents", "sha256"}
whose sha256 covers every document line - a truncated or edited file is refused. A file with a valid checksum is
still refused when a document appears twice, is stored under an id that is not its own, belongs to another patient than
the plan or state it is part of, or when a state revision is missing.
The file contains patient data: it is created readable by its owner only (POSIX) and must be stored encrypted.

Consistency of an export taken while the service runs: the state revisions (the commit points) are read FIRST.
Everything a state references was written before that state was committed, so it is present when the other
collections are read afterwards; documents written later are unreferenced and harmless. The file is also checked for
dangling references (a plan version whose header or days are missing) - such a backup is refused.

Restore rules (fail safe):
* the whole file is checked against the target FIRST; if any document exists with DIFFERENT content (a conflict),
  NOTHING is written and the conflicts are reported (a restore never rewrites history and never mixes two
  histories; plan data are append-only);
* a document that does not exist is created (``store.create`` - atomic);
* a document that exists with IDENTICAL content is left alone, so an interrupted restore is completed by running it
  again;
* the state revisions (the commit points) are restored LAST, so a plan is visible again only when its header and
  days are back; and each patient's NEWEST revision first, so an interrupted restore never shows a patient in an
  earlier state (for example without a critical-glucose hold that was set later).

This is a logical export of GMP's own data. Point-in-time recovery / managed exports of the Firestore project are a
separate platform decision (DEPLOYMENT.md); this tool does not replace them.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

from ...store import AlreadyExists, Store
from . import plan_store

# restore order: everything a state revision references first, the commit points (states) last
COLLECTIONS = (plan_store.SNAPSHOTS, plan_store.DAYS, plan_store.HEADERS, plan_store.REQUESTS, plan_store.EVENTS,
               plan_store.REGEN_INPUTS, plan_store.ASSERTIONS, plan_store.ASSESSMENTS, plan_store.PREFERENCES,
               plan_store.STATES)
#: collections a backup made before they existed does not name (it holds none of their documents)
ADDED_LATER = (plan_store.PREFERENCES,)


class BackupInvalid(ValueError):
    pass


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def _strip(doc: dict) -> tuple[str, dict]:
    return doc["id"], {k: v for k, v in doc.items() if k != "id"}


def export_lines(store: Store, now: datetime | None = None) -> list[str]:
    now = now or datetime.now(timezone.utc)
    read = {plan_store.STATES: store.query(plan_store.STATES)}     # commit points first (see the module docstring)
    for coll in COLLECTIONS:
        if coll != plan_store.STATES:
            read[coll] = store.query(coll)
    body, counts = [], {}
    for coll in COLLECTIONS:
        docs = read[coll]
        counts[coll] = len(docs)
        for d in sorted(docs, key=lambda x: x["id"]):
            doc_id, data = _strip(d)
            body.append(_canon({"collection": coll, "id": doc_id, "data": data,
                                "sha256": hashlib.sha256(_canon(data).encode()).hexdigest()}))
    total = hashlib.sha256("\n".join(body).encode()).hexdigest()
    head = _canon({"kind": "gmp_backup", "version": 1, "created_at": now.isoformat(), "collections": counts})
    tail = _canon({"kind": "end", "documents": len(body), "sha256": total})
    return [head, *body, tail]


def read_lines(path: str) -> list[str]:
    """The lines of a backup file. Not str.splitlines(): that also splits at characters a patient's or doctor's text may
    contain (U+2028, U+0085, ...), and an intact backup would then fail its integrity check."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().rstrip("\n").split("\n")
    except UnicodeDecodeError:
        raise BackupInvalid("not a GMP backup (not UTF-8 text)") from None


def _object(line: str, what: str) -> dict:
    try:
        obj = json.loads(line)
    except ValueError:
        obj = None
    if not isinstance(obj, dict):
        raise BackupInvalid(f"not a GMP backup ({what} is not a JSON object)")
    return obj


def parse(lines: list[str]) -> list[dict]:
    if len(lines) < 2:
        raise BackupInvalid("not a GMP backup (too short)")
    head, tail, body = _object(lines[0], "the header"), _object(lines[-1], "the trailer"), lines[1:-1]
    if head.get("kind") != "gmp_backup" or head.get("version") != 1 or tail.get("kind") != "end":
        raise BackupInvalid("not a GMP backup file (header / trailer)")
    if tail.get("documents") != len(body) or \
            hashlib.sha256("\n".join(body).encode()).hexdigest() != tail.get("sha256"):
        raise BackupInvalid("the backup is truncated or was modified (integrity check failed)")
    docs = [_object(b, f"line {n}") for n, b in enumerate(body, 2)]
    seen: Counter = Counter()
    for n, d in enumerate(docs, 2):
        if set(d) != {"collection", "id", "data", "sha256"} or not isinstance(d["data"], dict) or \
                not isinstance(d["id"], str) or not isinstance(d["collection"], str):
            raise BackupInvalid(f"line {n} is not a document record")
        if d["collection"] not in COLLECTIONS:
            raise BackupInvalid(f"unknown collection {d['collection']!r}")
        if hashlib.sha256(_canon(d["data"]).encode()).hexdigest() != d["sha256"]:
            raise BackupInvalid(f"document {d['collection']}/{d['id']} fails its checksum")
        seen[(d["collection"], d["id"])] += 1
        if seen[(d["collection"], d["id"])] > 1:
            raise BackupInvalid(f"document {d['collection']}/{d['id']} appears more than once")
    counts = Counter(d["collection"] for d in docs)
    stated = head.get("collections")
    if not isinstance(stated, dict) or {**dict.fromkeys(ADDED_LATER, 0), **stated} != \
            {c: counts[c] for c in COLLECTIONS}:
        raise BackupInvalid("collection counts differ from the documents")
    wrong = ownership_problems(docs)
    if wrong:
        raise BackupInvalid("the backup mixes documents that do not belong together: " + "; ".join(wrong[:5]))
    dangling = dangling_references(docs)
    if dangling:
        raise BackupInvalid("the backup has dangling references: " + "; ".join(dangling[:5]))
    return docs


def _own_id(coll: str, x: dict) -> str | None:
    """The id plan_store gives a document with this content (None: nothing in the content names it)."""
    try:
        return {plan_store.STATES: lambda: f"{x['patient_id']}_{x['revision']:08d}",
                plan_store.HEADERS: lambda: x["plan_id"],
                plan_store.DAYS: lambda: f"{x['plan_id']}_{x['day_index']:03d}",
                plan_store.SNAPSHOTS: lambda: x["snapshot_id"],
                plan_store.REQUESTS: lambda: f"{x['patient_id']}_{x['request_id']}",
                plan_store.EVENTS: lambda: plan_store.event_doc_id(x["patient_id"], x["event_id"]),
                plan_store.PREFERENCES: lambda: x["patient_id"],
                plan_store.ASSESSMENTS: lambda: x["assessment_id"]}.get(coll, lambda: None)()
    except (KeyError, TypeError, ValueError, AttributeError):
        return ""


def ownership_problems(docs: list[dict]) -> list[str]:
    """Every document is stored under its own id; a plan's days and the state that shows it have the plan's patient;
    each patient's state revisions are complete."""
    problems = [f"{d['collection']}/{d['id']} is not the id of its content" for d in docs
                if _own_id(d["collection"], d["data"]) not in (None, d["id"])]
    if problems:
        return problems
    owner = {d["id"]: d["data"].get("patient_id") for d in docs if d["collection"] == plan_store.HEADERS}
    revisions: dict[str, list[int]] = {}
    for d in docs:
        x = d["data"]
        if d["collection"] == plan_store.DAYS and owner.get(x["plan_id"], x.get("patient_id")) != x.get("patient_id"):
            problems.append(f"day {d['id']} belongs to another patient than its plan")
        if d["collection"] == plan_store.STATES:
            revisions.setdefault(x["patient_id"], []).append(x["revision"])
            problems += [f"state {d['id']}: plan {v.get('plan_id')} belongs to another patient"
                         for v in x.get("versions") or () if owner.get(v.get("plan_id"), x["patient_id"]) != x["patient_id"]]
    problems += [f"the state revisions of {uid} are not complete" for uid, found in revisions.items()
                 if sorted(found) != list(range(1, len(found) + 1))]
    return problems


def unreadable(docs: list[dict]) -> list[str]:
    """Reads every state and every plan it shows exactly as the service does (in memory), and lists what it could not
    show. Such a plan was already unreadable when the backup was made; it does not stop a restore of the rest."""
    from ...store import SqliteStore
    store, problems = SqliteStore(":memory:"), []
    for d in docs:
        store.create(d["collection"], d["id"], d["data"])
    for uid in sorted({d["data"]["patient_id"] for d in docs if d["collection"] == plan_store.STATES}):
        try:
            state = plan_store.state_history(store, uid)[-1]
        except ValueError:
            problems.append(f"the states of {uid}")
            continue
        for v in state.versions:
            try:
                plan_store.visible_plan(store, state, v.plan_id)
            except plan_store.PlanUnreadable:
                problems.append(f"plan {v.plan_id}")
    return problems


def dangling_references(docs: list[dict]) -> list[str]:
    """Every plan version named by a state needs its header, and the header's day_count days, in the same file."""
    headers = {d["id"]: d["data"] for d in docs if d["collection"] == plan_store.HEADERS}
    days: dict[str, int] = {}
    for d in docs:
        if d["collection"] == plan_store.DAYS:
            days[d["data"].get("plan_id")] = days.get(d["data"].get("plan_id"), 0) + 1
    problems = []
    for d in docs:
        if d["collection"] != plan_store.STATES:
            continue
        for v in d["data"].get("versions") or ():
            pid = v.get("plan_id")
            if pid not in headers:
                problems.append(f"state {d['id']}: plan {pid} has no header")
            elif days.get(pid, 0) != headers[pid].get("day_count"):
                problems.append(f"state {d['id']}: plan {pid} has {days.get(pid, 0)} of "
                                f"{headers[pid].get('day_count')} days")
    return problems


def _same(existing: dict | None, data: dict) -> bool:
    return existing is not None and _canon({k: v for k, v in existing.items() if k != "id"}) == _canon(data)


def plan_restore(store: Store, docs: list[dict]) -> dict:
    """Dry run: classify every document against the target; writes nothing."""
    missing, identical, conflicts = [], 0, []
    for d in docs:
        existing = store.get(d["collection"], d["id"])
        if existing is None:
            missing.append(d)
        elif _same(existing, d["data"]):
            identical += 1
        else:
            conflicts.append(f"{d['collection']}/{d['id']}")
    return {"missing": missing, "identical": identical, "conflicts": conflicts}


def restore(store: Store, lines: list[str]) -> dict:
    """All-or-nothing on conflicts: the target is checked first; with any conflict nothing is written."""
    docs = parse(lines)
    order = {c: i for i, c in enumerate(COLLECTIONS)}
    plan = plan_restore(store, docs)
    report = {"created": 0, "identical": plan["identical"], "conflicts": plan["conflicts"],
              "restored": not plan["conflicts"]}
    if plan["conflicts"]:
        return report
    newest_first = lambda d: -d["data"]["revision"] if d["collection"] == plan_store.STATES else 0      # noqa: E731
    for d in sorted(plan["missing"], key=lambda x: (order[x["collection"]], newest_first(x), x["id"])):
        try:
            store.create(d["collection"], d["id"], d["data"])
            report["created"] += 1
        except AlreadyExists:                       # written concurrently since the check
            if _same(store.get(d["collection"], d["id"]), d["data"]):
                report["identical"] += 1
            else:                                   # stop before any later document (states come last)
                report["conflicts"].append(f"{d['collection']}/{d['id']}")
                report["restored"] = False
                return report
    return report


def rotate(store: Store, folder: str, keep: int, now: datetime) -> dict:
    """One scheduled backup. The file gets its final name only after it was written completely and verified, and an old
    backup is deleted only after that, so a failure never leaves fewer good backups than before. Only files with this
    command's own names are ever deleted. How many to keep is the operator's choice: there is no default."""
    if keep < 1:
        raise ValueError("keep must be 1 or more")
    name = f"gmp-backup-{now.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}.jsonl"
    final, part = os.path.join(folder, name), os.path.join(folder, f".{name}.part")
    if os.path.exists(final):
        raise FileExistsError(final)
    try:
        _write(part, export_lines(store))
        report = _verified(read_lines(part))
        os.rename(part, final)
    finally:
        if os.path.exists(part):
            os.remove(part)
    ours = sorted(f for f in os.listdir(folder) if re.fullmatch(r"gmp-backup-\d{8}T\d{6}Z\.jsonl", f))
    # a backup that shows damage in the database is kept, but never replaces an older, better one
    removed = [] if report["unreadable"] else ours[:-keep]
    for f in removed:
        os.remove(os.path.join(folder, f))
    return {"file": final, **report, "removed": removed, "kept": len(ours) - len(removed)}


def _write(path: str, lines: list[str]) -> None:
    private = lambda p, flags: os.open(p, flags, 0o600)                                                 # noqa: E731
    with open(path, "x", encoding="utf-8", newline="\n", opener=private) as f:       # never overwrite a backup
        f.write("\n".join(lines) + "\n")
        f.flush()
        os.fsync(f.fileno())


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "rotate" and argv[2].isdigit() and int(argv[2]) > 0:
        from ...store import get_store
        report = rotate(get_store(), argv[1], int(argv[2]), datetime.now(timezone.utc))
        print(json.dumps(report))
        return int(bool(report["unreadable"]))
    if len(argv) != 2 or argv[0] not in ("export", "verify", "check", "restore"):
        print(__doc__.split("\n\n")[1])
        return 2
    try:
        return _run(*argv)
    except BackupInvalid as exc:
        print(json.dumps({"valid": False, "problem": str(exc)}))
        return 1


def _verified(lines: list[str]) -> dict:
    docs = parse(lines)
    return {"valid": True, "documents": len(docs), "unreadable": unreadable(docs)}


def _run(cmd: str, path: str) -> int:
    if cmd == "verify":
        report = _verified(read_lines(path))
        print(json.dumps(report))
        return int(bool(report["unreadable"]))
    from ...store import get_store
    store = get_store()
    if cmd == "export":
        lines = export_lines(store)
        _write(path, lines)
        print(json.dumps({"exported": len(lines) - 2, "file": path}))
        report = _verified(read_lines(path))            # found now, not on the day the backup is needed
        if report["unreadable"]:
            print(json.dumps(report))
        return int(bool(report["unreadable"]))
    lines = read_lines(path)
    if cmd == "check":
        plan = plan_restore(store, parse(lines))
        print(json.dumps({"would_create": len(plan["missing"]), "identical": plan["identical"],
                          "conflicts": plan["conflicts"]}))
        return 0 if not plan["conflicts"] else 1
    rep = restore(store, lines)
    print(json.dumps(rep))
    return 0 if not rep["conflicts"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
