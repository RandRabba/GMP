"""GMP logical backup and verified restore (app/gmp/meal_plans/backup.py). SYNTHETIC fixtures only."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from app.gmp.meal_plans import backup, plan_store  # noqa: E402
from app.store import SqliteStore, StoreUnavailable  # noqa: E402
from test_gmp_meal_replacement import A, H, confirm, env, make_plan, suitable  # noqa: E402,F401


def _filled(env):
    plan = make_plan(env)
    _, data = suitable(env, plan)
    assert confirm(env, plan["plan_id"], data["chosen"]["assessment_id"]).status_code == 201
    return plan


def test_export_restore_round_trip_into_an_empty_store_brings_back_the_same_plans(env, tmp_path):
    _filled(env)
    lines = backup.export_lines(env["store"])
    assert json.loads(lines[0])["kind"] == "gmp_backup" and json.loads(lines[-1])["kind"] == "end"
    target = SqliteStore(str(tmp_path / "restored.db"))
    rep = backup.restore(target, lines)
    assert rep["conflicts"] == [] and rep["created"] == len(lines) - 2
    src_state, dst_state = plan_store.load_state(env["store"], A), plan_store.load_state(target, A)
    assert src_state == dst_state
    for v in src_state.versions:                                   # every version readable and contract-valid
        assert plan_store.load_plan(target, v.plan_id, A) == plan_store.load_plan(env["store"], v.plan_id, A)


def test_restoring_twice_is_idempotent_and_never_overwrites(env, tmp_path):
    _filled(env)
    lines = backup.export_lines(env["store"])
    again = backup.restore(env["store"], lines)                    # restore onto the live store itself
    assert again["created"] == 0 and again["conflicts"] == [] and again["identical"] == len(lines) - 2
    # a changed document in the target is reported as a conflict and left untouched
    doc = env["store"].query(plan_store.REQUESTS)[0]
    env["store"].set(plan_store.REQUESTS, doc["id"], {**{k: v for k, v in doc.items() if k != "id"},
                                                      "outcome": "tampered"})
    rep = backup.restore(env["store"], lines)
    assert rep["conflicts"] == [f"{plan_store.REQUESTS}/{doc['id']}"]
    assert env["store"].get(plan_store.REQUESTS, doc["id"])["outcome"] == "tampered"


@pytest.mark.parametrize("damage", ["truncate", "edit", "header"])
def test_a_damaged_backup_is_refused(env, damage):
    _filled(env)
    lines = backup.export_lines(env["store"])
    if damage == "truncate":
        lines = lines[:3] + lines[-1:]
    elif damage == "edit":
        lines[2] = lines[2].replace('"id":"', '"id":"X', 1)          # a changed document id
    else:
        lines[0] = json.dumps({"kind": "something_else"})
    with pytest.raises(backup.BackupInvalid):
        backup.restore(SqliteStore(":memory:"), lines)


def test_states_are_restored_last_so_no_plan_is_visible_without_its_documents():
    order = backup.COLLECTIONS
    assert order[-1] == plan_store.STATES
    assert order.index(plan_store.DAYS) < order.index(plan_store.STATES)
    assert order.index(plan_store.HEADERS) < order.index(plan_store.STATES)


def test_the_cli_refuses_to_overwrite_an_existing_backup(tmp_path, monkeypatch):
    target = tmp_path / "b.jsonl"
    target.write_text("existing", encoding="utf-8")
    store = SqliteStore(str(tmp_path / "x.db"))
    monkeypatch.setattr("app.store.get_store", lambda: store)
    with pytest.raises(FileExistsError):
        backup.main(["export", str(target)])
    assert target.read_text(encoding="utf-8") == "existing"


def _rebuilt(lines, keep):
    """A backup with some document lines removed but a VALID integrity record (to reach the reference check)."""
    import hashlib
    head, body = json.loads(lines[0]), [b for b in lines[1:-1] if keep(json.loads(b))]
    counts = {c: 0 for c in head["collections"]}
    for b in body:
        counts[json.loads(b)["collection"]] += 1
    head["collections"] = counts
    tail = {"kind": "end", "documents": len(body), "sha256": hashlib.sha256("\n".join(body).encode()).hexdigest()}
    return [json.dumps(head), *body, json.dumps(tail)]


def test_with_any_conflict_a_restore_writes_nothing(env, tmp_path):
    _filled(env)
    lines = backup.export_lines(env["store"])
    target = SqliteStore(str(tmp_path / "t.db"))
    req = env["store"].query(plan_store.REQUESTS)[0]
    target.create(plan_store.REQUESTS, req["id"], {"outcome": "a different history"})
    rep = backup.restore(target, lines)
    assert rep["restored"] is False and rep["created"] == 0
    assert rep["conflicts"] == [f"{plan_store.REQUESTS}/{req['id']}"]
    for coll in backup.COLLECTIONS:                                 # only the pre-existing document is there
        assert len(target.query(coll)) == (1 if coll == plan_store.REQUESTS else 0)


def test_an_interrupted_restore_is_completed_by_running_it_again(env, tmp_path):
    _filled(env)
    lines = backup.export_lines(env["store"])
    target = SqliteStore(str(tmp_path / "t.db"))

    class Crashing:
        def __init__(self, inner, after):
            self.inner, self.left = inner, after

        def __getattr__(self, name):
            return getattr(self.inner, name)

        def create(self, *a, **k):
            if self.left == 0:
                raise RuntimeError("simulated crash")
            self.left -= 1
            return self.inner.create(*a, **k)

    with pytest.raises(RuntimeError):
        backup.restore(Crashing(target, 5), lines)
    assert target.query(plan_store.STATES) == []                     # no plan visible after the crash
    rep = backup.restore(target, lines)
    assert rep["restored"] and rep["identical"] == 5 and rep["created"] == len(lines) - 2 - 5
    assert plan_store.load_state(target, A) == plan_store.load_state(env["store"], A)


@pytest.mark.parametrize("missing", ["header", "day"])
def test_a_backup_with_a_dangling_plan_reference_is_refused(env, missing):
    _filled(env)
    lines = backup.export_lines(env["store"])
    coll = plan_store.HEADERS if missing == "header" else plan_store.DAYS
    victim = next(json.loads(b)["id"] for b in lines[1:-1] if json.loads(b)["collection"] == coll)
    broken = _rebuilt(lines, lambda d: not (d["collection"] == coll and d["id"] == victim))
    with pytest.raises(backup.BackupInvalid, match="dangling"):
        backup.parse(broken)
    assert backup.parse(_rebuilt(lines, lambda d: True))             # the rebuild itself is valid


def test_an_export_reads_the_commit_points_first(env):
    _filled(env)
    seen = []

    class Recording:
        def __init__(self, inner):
            self.inner = inner

        def query(self, coll, *a, **k):
            seen.append(coll)
            return self.inner.query(coll, *a, **k)

    backup.export_lines(Recording(env["store"]))
    assert seen[0] == plan_store.STATES and sorted(seen) == sorted(backup.COLLECTIONS)


def test_the_check_command_reports_and_writes_nothing(env, tmp_path, monkeypatch, capsys):
    _filled(env)
    f = tmp_path / "b.jsonl"
    f.write_text("\n".join(backup.export_lines(env["store"])) + "\n", encoding="utf-8")
    target = SqliteStore(str(tmp_path / "t.db"))
    monkeypatch.setattr("app.store.get_store", lambda: target)
    assert backup.main(["check", str(f)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["would_create"] > 0 and out["conflicts"] == []
    assert all(target.query(c) == [] for c in backup.COLLECTIONS)


class _Flaky:
    """A store whose reads (query) or writes (create) fail with the store's own StoreUnavailable after N calls."""
    def __init__(self, inner, op, after):
        self.inner, self.op, self.left = inner, op, after

    def __getattr__(self, name):
        attr = getattr(self.inner, name)
        if name != self.op:
            return attr

        def call(*a, **k):
            from app.store import StoreUnavailable
            if self.left == 0:
                raise StoreUnavailable("simulated outage")
            self.left -= 1
            return attr(*a, **k)
        return call


def test_a_storage_failure_during_export_leaves_no_backup_file(env, tmp_path, monkeypatch):
    from app.store import StoreUnavailable
    _filled(env)
    out = tmp_path / "b.jsonl"
    monkeypatch.setattr("app.store.get_store", lambda: _Flaky(env["store"], "query", 3))
    with pytest.raises(StoreUnavailable):
        backup.main(["export", str(out)])
    assert not out.exists()                                          # never a partial / misleading backup


def test_a_storage_failure_during_restore_is_recovered_by_running_it_again(env, tmp_path):
    from app.store import StoreUnavailable
    _filled(env)
    lines = backup.export_lines(env["store"])
    target = SqliteStore(str(tmp_path / "t.db"))
    with pytest.raises(StoreUnavailable):
        backup.restore(_Flaky(target, "create", 7), lines)
    assert target.query(plan_store.STATES) == []                     # commit points come last: nothing visible
    rep = backup.restore(target, lines)
    assert rep["restored"] and rep["conflicts"] == [] and rep["identical"] == 7
    assert plan_store.load_state(target, A) == plan_store.load_state(env["store"], A)


def test_a_restored_store_passes_the_same_verification_and_exports_the_same_documents(env, tmp_path):
    _filled(env)
    lines = backup.export_lines(env["store"])
    target = SqliteStore(str(tmp_path / "t.db"))
    assert backup.restore(target, lines)["restored"]
    again = backup.export_lines(target)
    assert again[1:-1] == lines[1:-1]                                # identical document lines and checksums
    assert backup.parse(again)                                       # and the re-export verifies


def _changed(lines, change):
    """The backup after ``change(documents)``, with VALID checksums (not mere file damage)."""
    import hashlib
    out, docs = [], [json.loads(b) for b in lines[1:-1]]
    change(docs)
    for d in docs:
        d["sha256"] = hashlib.sha256(backup._canon(d["data"]).encode()).hexdigest()
        out.append(backup._canon(d))
    return _rebuilt([lines[0], *out, lines[-1]], lambda d: True)


def _critical(env, n):
    import gmp_meal_plan_fixtures as fx
    from datetime import timedelta
    from app.gmp.meal_plans import orchestrator
    from app.gmp.meal_plans.state import GlucoseEvent
    env["clock"]["now"] += timedelta(minutes=1)
    now = env["clock"]["now"]
    return orchestrator.handle_glucose_event(
        env["store"], now=now, engine=env["engine"]["engine"], bundle=fx.bundle(A), event=GlucoseEvent(
            event_id=f"ev-{n}", patient_id=A, reading_id=f"rd-{n}", measured_at=now, classification="critical",
            classification_source="SYNTHETIC"))


def _on_hold(env):
    make_plan(env)
    _critical(env, 1)
    _critical(env, 2)
    assert plan_store.load_state(env["store"], A).active_hold is not None


def _empty(store):
    return all(store.query(c) == [] for c in backup.COLLECTIONS)


def test_unusual_line_separators_in_a_text_do_not_make_a_backup_unusable(env, tmp_path, monkeypatch):
    _on_hold(env)
    note = "first\u2028second\u0085third \u0645\u0644\u0627\u062d\u0638\u0629"
    env["clock"]["now"] = env["clock"]["now"].replace(second=30)
    assert env["client"].post("/gmp/meal-plans/holds/clear", headers=H("doctor1"),
                              json={"patient_uid": A, "decision_reference": note}).status_code == 200
    f, target = tmp_path / "b.jsonl", SqliteStore(str(tmp_path / "t.db"))
    monkeypatch.setattr("app.store.get_store", lambda: env["store"])
    assert backup.main(["export", str(f)]) == 0 and backup.main(["verify", str(f)]) == 0
    f.write_bytes(f.read_bytes().replace(b"\n", b"\r\n"))                         # e.g. saved again by a Windows tool
    monkeypatch.setattr("app.store.get_store", lambda: target)
    assert backup.main(["restore", str(f)]) == 0
    assert plan_store.load_state(target, A).holds[-1].decision_reference == note


def test_an_interrupted_restore_never_shows_a_patient_without_the_later_hold(env, tmp_path):
    from app.store import StoreUnavailable
    _on_hold(env)
    lines = backup.export_lines(env["store"])
    states = len(env["store"].query(plan_store.STATES))
    for restored_states in range(states):
        target = SqliteStore(str(tmp_path / f"t{restored_states}.db"))
        with pytest.raises(StoreUnavailable):
            backup.restore(_Flaky(target, "create", len(lines) - 2 - states + restored_states), lines)
        seen = plan_store.load_state(target, A)
        assert seen is None if restored_states == 0 else seen.active_hold is not None
        assert backup.restore(target, lines)["restored"]                        # completed by running it again
        assert plan_store.state_history(target, A) == plan_store.state_history(env["store"], A)


def _first(collection, **where):
    """A change applied to the first document of a collection that matches."""
    return lambda change: lambda docs: change(next(
        d for d in docs if d["collection"] == collection and where.items() <= d["data"].items()))


@pytest.mark.parametrize("name, change", [
    ("another patient's day", _first(plan_store.DAYS)(lambda d: d["data"].update(patient_id="patient-x"))),
    ("another patient's plan", _first(plan_store.HEADERS)(lambda d: d["data"].update(patient_id="patient-x"))),
    ("a day under a wrong id", _first(plan_store.DAYS, day_index=1)(lambda d: d["data"].update(day_index=2))),
    ("a state under a wrong id", _first(plan_store.STATES)(lambda d: d.update(id="patient-x_00000001"))),
    ("a request of another patient", _first(plan_store.REQUESTS)(lambda d: d["data"].update(patient_id="patient-x"))),
])
def test_a_backup_that_mixes_patients_or_plans_is_refused_and_writes_nothing(env, name, change):
    _filled(env)
    lines, target = backup.export_lines(env["store"]), SqliteStore(":memory:")
    with pytest.raises(backup.BackupInvalid, match="do not belong together"):
        backup.restore(target, _changed(lines, change))
    assert _empty(target)


def test_a_backup_with_a_missing_state_revision_or_a_repeated_document_is_refused(env):
    _filled(env)
    lines, target = backup.export_lines(env["store"]), SqliteStore(":memory:")
    with pytest.raises(backup.BackupInvalid, match="not complete"):
        backup.restore(target, _rebuilt(lines, lambda d: d["data"].get("revision") != 1))
    request = next(b for b in lines[1:-1] if json.loads(b)["collection"] == plan_store.REQUESTS)
    other = _changed([lines[0], request, lines[-1]], lambda docs: docs[0]["data"].update(outcome="other"))[1]
    for extra in (request, other):
        with pytest.raises(backup.BackupInvalid, match="more than once"):
            backup.restore(target, _rebuilt([*lines[:-1], extra, lines[-1]], lambda d: True))
    assert _empty(target)


@pytest.mark.parametrize("content", [
    b"", b"\n", b"{\n}", b"[]\n[]", b"1\n2", b"null\nnull", b"not json\nat all", b"\xff\xfe\x00",
    b'{"kind":"gmp_backup","version":1}\n{"kind":"end"}',
    b'{"kind":"gmp_backup","version":1,"collections":[]}\n{"kind":"end","documents":0,"sha256":'
    b'"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}'])
def test_a_file_that_is_no_backup_is_refused_with_one_line_and_no_traceback(tmp_path, monkeypatch, capsys, content):
    f, target = tmp_path / "x.jsonl", SqliteStore(str(tmp_path / "t.db"))
    f.write_bytes(content)
    monkeypatch.setattr("app.store.get_store", lambda: target)
    for command in ("verify", "check", "restore"):
        assert backup.main([command, str(f)]) == 1
        out = json.loads(capsys.readouterr().out)
        assert out["valid"] is False and out["problem"]
    assert _empty(target)


def test_verify_reads_every_plan_as_the_service_does_and_names_an_unreadable_one(env, tmp_path, monkeypatch, capsys):
    plan = _filled(env)
    day = _first(plan_store.DAYS, plan_id=plan["plan_id"])(lambda d: d["data"].update(day="damaged", meals="damaged"))
    damaged = _changed(backup.export_lines(env["store"]), day)
    f = tmp_path / "b.jsonl"
    f.write_text("\n".join(damaged) + "\n", encoding="utf-8")
    assert backup.main(["verify", str(f)]) == 1
    assert json.loads(capsys.readouterr().out)["unreadable"] == [f"plan {plan['plan_id']}"]
    # an export of such data is kept, and says so at once
    monkeypatch.setattr("app.gmp.meal_plans.backup.export_lines", lambda store: damaged)
    monkeypatch.setattr("app.store.get_store", lambda: env["store"])
    assert backup.main(["export", str(tmp_path / "c.jsonl")]) == 1
    assert plan["plan_id"] in capsys.readouterr().out and (tmp_path / "c.jsonl").exists()


# ------------------------------------------------------------------------------------------- the scheduled backup
T0 = datetime(2026, 12, 1, 2, 0, tzinfo=timezone.utc)


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "backups").mkdir()
    return tmp_path / "backups"


def _names(folder):
    return sorted(p.name for p in folder.iterdir())


def test_a_scheduled_backup_is_verified_dated_and_only_the_newest_are_kept(env, folder):
    _filled(env)
    others = ["gmp-backup-manual.jsonl", "gmp-backup-20260101T000000Z.jsonl.enc", "notes.txt"]
    for name in others:
        (folder / name).write_text("not made by rotate", encoding="utf-8")
    reports = [backup.rotate(env["store"], str(folder), 2, T0 + timedelta(days=n)) for n in range(4)]
    assert [r["removed"] for r in reports] == [[], [], ["gmp-backup-20261201T020000Z.jsonl"],
                                               ["gmp-backup-20261202T020000Z.jsonl"]]
    assert reports[-1]["kept"] == 2 and reports[-1]["valid"] and reports[-1]["documents"] > 0
    assert _names(folder) == sorted(others + ["gmp-backup-20261203T020000Z.jsonl", "gmp-backup-20261204T020000Z.jsonl"])
    target = SqliteStore(":memory:")
    assert backup.restore(target, backup.read_lines(reports[-1]["file"]))["restored"]
    assert plan_store.load_state(target, A) == plan_store.load_state(env["store"], A)


@pytest.mark.parametrize("failure", ["storage", "disk", "invalid"])
def test_a_failed_scheduled_backup_keeps_every_earlier_one_and_leaves_no_half_file(env, folder, monkeypatch, failure):
    _filled(env)
    for n in range(2):
        backup.rotate(env["store"], str(folder), 2, T0 + timedelta(days=n))
    before = _names(folder)

    def fail(*a, **k):
        raise {"storage": StoreUnavailable, "disk": OSError, "invalid": backup.BackupInvalid}[failure]("synthetic")
    where = {"storage": (env["store"], "query"), "disk": (backup.os, "fsync"), "invalid": (backup, "_verified")}[failure]
    monkeypatch.setattr(*where, fail)
    with pytest.raises((StoreUnavailable, OSError, backup.BackupInvalid)):
        backup.rotate(env["store"], str(folder), 1, T0 + timedelta(days=2))
    assert _names(folder) == before


def test_a_backup_of_a_damaged_database_never_replaces_the_older_better_ones(env, folder, monkeypatch, capsys):
    plan = _filled(env)
    for n in range(3):
        backup.rotate(env["store"], str(folder), 9, T0 + timedelta(days=n))
    day = next(d for d in env["store"].query(plan_store.DAYS) if d["plan_id"] == plan["plan_id"])
    env["store"].set(plan_store.DAYS, day["id"], {**{k: v for k, v in day.items() if k != "id"}, "day": "damaged", "meals": "damaged"})
    monkeypatch.setattr("app.store.get_store", lambda: env["store"])
    assert backup.main(["rotate", str(folder), "1"]) == 1                          # the scheduler sees a failed job
    report = json.loads(capsys.readouterr().out)
    assert report["unreadable"] and report["removed"] == [] and report["kept"] == 4 == len(_names(folder))


def test_the_rotate_command_needs_the_number_to_keep_and_never_overwrites(env, folder, monkeypatch, capsys):
    monkeypatch.setattr("app.store.get_store", lambda: env["store"])
    for bad in ([], ["0"], ["-1"], ["all"]):
        assert backup.main(["rotate", str(folder), *bad]) == 2
    assert _names(folder) == []
    assert backup.main(["rotate", str(folder), "3"]) == 0
    backup.rotate(env["store"], str(folder), 3, T0)
    with pytest.raises(FileExistsError):
        backup.rotate(env["store"], str(folder), 3, T0)
    assert len(_names(folder)) == 2
