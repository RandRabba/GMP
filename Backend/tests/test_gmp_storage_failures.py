"""Every single storage operation of every GMP request fails once - before it runs, or after it was applied (an unknown
outcome) - and once more the answer of a request is lost on the way to the client.

The rules checked: GMP answers 503 and never 500; the stored state stays consistent; repeating the same request (same
request id / event id) ends in the same result as an undisturbed request. SYNTHETIC fixtures only."""
from __future__ import annotations

import http.client
import json
import random
import threading
import time
from datetime import timedelta

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import uvicorn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import lifecycle, orchestrator, plan_store, replacements  # noqa: E402
from app.gmp.meal_plans.metrics import metrics  # noqa: E402
from app.gmp.meal_plans.service_auth import GMP, SYSTEM, encode_assertion  # noqa: E402
from app.gmp.meal_plans.state import GlucoseEvent  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as routes  # noqa: E402
from app.store import CreateOutcomeUnknown, StoreReadFailed, StoreWriteOutcomeUnknown  # noqa: E402
from test_gmp_meal_replacement import A, H, confirm, env, make_plan, suitable  # noqa: E402,F401

OPS = ("get", "query", "create", "set", "update", "delete")


def assert_consistent(store, uid):
    """What must hold after any failure or interleaving. Returns the state (None: nothing stored yet)."""
    history = plan_store.state_history(store, uid)
    if not history:
        return None
    assert [s.revision for s in history] == list(range(1, len(history) + 1))
    st = history[-1]
    current = [v.plan_id for v in st.versions if v.status == "active"]
    assert current == ([st.active_plan_id] if st.active_plan_id else [])
    assert len({v.request_id for v in st.versions}) == len(st.versions)          # one version per request
    for v in st.versions:
        plan_store.visible_plan(store, st, v.plan_id)                            # complete and readable
    regenerated = [v for v in st.versions if v.trigger == "critical_glucose_regeneration"]
    assert len(regenerated) <= len(st.episodes)                                  # at most one per critical episode
    assert len({v.trigger_event_id for v in regenerated}) == len(regenerated)
    return st


class Failing:
    """Inside the block, storage operation number ``n`` raises; with ``applied`` a write is carried out first."""

    def __init__(self, store, monkeypatch, n, applied):
        self.store, self.patch, self.n, self.applied, self.hit = store, monkeypatch, n, applied, None
        self.lock, self.count = threading.Lock(), 0

    def _wrap(self, op, real):
        def call(*a, **k):
            with self.lock:
                i, self.count = self.count, self.count + 1
            if i != self.n:
                return real(*a, **k)
            self.hit = f"{op} {a[0]}"
            if op in ("get", "query"):
                raise StoreReadFailed("synthetic")
            if self.applied:
                real(*a, **k)
            raise (CreateOutcomeUnknown if op == "create" else StoreWriteOutcomeUnknown)("synthetic")
        return call

    def __enter__(self):
        self.context = self.patch.context()
        m = self.context.__enter__()
        for op in OPS:
            m.setattr(self.store, op, self._wrap(op, getattr(self.store, op)))
        return self

    def __exit__(self, *exc):
        self.context.__exit__(*exc)


@pytest.fixture
def client(env):
    metrics.reset()
    app.dependency_overrides[routes.get_doctor_authority] = lambda: AnyDoctor()
    return TestClient(app, raise_server_exceptions=False)


class AnyDoctor:
    def linked_doctor(self, doctor, patient_uid):
        return doctor.uid


def service(purpose, subject):
    return {"X-DMS-Service-Assertion": encode_assertion(issuer=SYSTEM, audience=GMP, subject=subject, purpose=purpose)}


def ask(client, uid, rid="req-000001"):
    return client.post("/gmp/meal-plans", headers=H(uid), json={
        "request_id": rid, "duration_days": 7, "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"})


def critical(env, client, uid, n):
    at = fx.NOW + timedelta(minutes=n)
    env["clock"]["now"] = max(env["clock"]["now"], at + timedelta(seconds=10))
    return client.post("/gmp/internal/glucose-events", headers=service("gmp.glucose_event", uid), json={
        "event": {"event_id": f"ev-{n}", "patient_id": uid, "reading_id": f"rd-{n}", "measured_at": at.isoformat(),
                  "classification": "critical", "classification_source": "SYNTHETIC"},
        "bundle": fx.bundle(uid).model_dump(mode="json")})


def run_owed(env, client, uid):
    """The scheduler's retry, after a possibly lost claim has expired."""
    env["clock"]["now"] += lifecycle.CLAIM_LEASE + timedelta(minutes=1)
    return client.post("/gmp/internal/regenerations/run", headers=service("gmp.regeneration_retry", uid),
                       json={"patient_uid": uid})


def clear(client, uid):
    return client.post("/gmp/meal-plans/holds/clear", headers=H("doctor1"),
                       json={"patient_uid": uid, "decision_reference": "synthetic-1"})


def expect(st, versions, *, hold=False, cleared=0):
    assert st is not None and len(st.versions) == versions and (st.active_hold is not None) == hold
    assert sum(h.cleared_at is not None for h in st.holds) == cleared


def prepare_nothing(env, client, uid):
    return None


def prepare_plan(env, client, uid):
    assert ask(client, uid).status_code == 201


def prepare_choice(env, client, uid):
    plan = ask(client, uid).json()["plan"]
    return plan["plan_id"], suitable(env, plan, uid=uid)[1]["chosen"]["assessment_id"]


def prepare_episode(env, client, uid):
    prepare_plan(env, client, uid)
    assert critical(env, client, uid, 1).status_code == 202


def prepare_hold(env, client, uid):
    prepare_episode(env, client, uid)
    assert critical(env, client, uid, 2).json()["action"] == "hold_set"


def then_run(env, client, uid):
    assert run_owed(env, client, uid).status_code == 200


HELD = "new plan during a hold"                   # the only request here whose correct answer is a refusal (409)
# request: (preparation, the request, what the scheduler does later, the only correct final state)
CHANGES = {
    "new plan": (prepare_nothing, lambda e, c, u, p: ask(c, u), None, dict(versions=1)),
    "repeated plan request": (prepare_plan, lambda e, c, u, p: ask(c, u), None, dict(versions=1)),
    "replacement": (prepare_choice, lambda e, c, u, p: confirm({"client": c}, *p, uid=u), None, dict(versions=2)),
    "first critical reading": (prepare_plan, lambda e, c, u, p: critical(e, c, u, 1), then_run, dict(versions=2)),
    "second critical reading": (prepare_episode, lambda e, c, u, p: critical(e, c, u, 2), then_run,
                                dict(versions=2, hold=True)),
    "clearing a hold": (prepare_hold, lambda e, c, u, p: clear(c, u), None, dict(versions=2, cleared=1)),
    HELD: (prepare_hold, lambda e, c, u, p: ask(c, u, "req-held-01"), None, dict(versions=2, hold=True)),
}


@pytest.mark.parametrize("applied", [False, True], ids=["not applied", "applied"])
@pytest.mark.parametrize("name", CHANGES)
def test_a_change_survives_the_failure_of_any_storage_operation(env, client, monkeypatch, name, applied):
    prepare, request, later, final = CHANGES[name]
    for n in range(100):
        uid = f"sweep-{n:03d}"
        env["clock"]["now"] = fx.NOW
        env["source"].bundles[uid] = fx.bundle(uid)
        prepared = prepare(env, client, uid)
        before = plan_store.load_state(env["store"], uid)
        with Failing(env["store"], monkeypatch, n, applied) as failing:
            first = request(env, client, uid, prepared)
        where = f"operation {n} ({failing.hit})"
        answers = (409, 503) if name == HELD else (200, 201, 202, 503)
        assert first.status_code in answers, f"{where}: {first.status_code} {first.text[:200]}"
        assert_consistent(env["store"], uid)
        again = request(env, client, uid, prepared)
        done = (200, 201, 202) if name != "clearing a hold" else (200, 409)      # 409: it was already cleared
        if name == HELD:
            done = (409,)
        assert again.status_code in done, f"{where}: {again.status_code} {again.text[:200]}"
        if later:
            later(env, client, uid)
        st = assert_consistent(env["store"], uid)
        expect(st, **final)
        if name == HELD:                                                         # no new plan, and the same hold
            assert again.json()["status"] == "on_hold", where
            assert (st.versions, st.active_plan_id, st.active_hold) == \
                (before.versions, before.active_plan_id, before.active_hold), where
        if "plan" in again.json():
            assert again.json()["plan"]["plan_id"] == st.active_plan_id
        if failing.hit is None:
            assert n > 2
            return
    raise AssertionError("the request never finished without a failure")


def test_a_view_or_check_answers_503_when_any_storage_operation_fails(env, client, monkeypatch):
    plan = make_plan(env)
    pid, (template, _) = plan["plan_id"], suitable(env, plan)
    slot = {"day_index": 2, "slot_id": "breakfast"}
    get = lambda path, uid=A: lambda: client.get(path, headers=H(uid))                               # noqa: E731
    post = lambda path, body: lambda: client.post(path, json=body, headers=H(A))                     # noqa: E731
    calls = {
        "active": get("/gmp/meal-plans/active"), "history": get("/gmp/meal-plans/history"),
        "status": get("/gmp/meal-plans/status"), "one plan": get(f"/gmp/meal-plans/{pid}"),
        "meals": get(f"/gmp/meal-plans/{pid}/replacements/meals?day_index=2&slot_id=breakfast"),
        "assess": post(f"/gmp/meal-plans/{pid}/replacements/assess", {**slot, "template_id": template}),
        "options": post(f"/gmp/meal-plans/{pid}/replacements/options", {**slot, "exclude": []}),
        "doctor view": get(f"/gmp/clinician/patients/{A}/hold", "doctor1"),
        "purge": lambda: client.post("/gmp/internal/assessments/purge", json={},
                                     headers=service("gmp.assessment_purge", "gmp-maintenance")),
        "run": lambda: client.post("/gmp/internal/regenerations/run", json={"patient_uid": A},
                                   headers=service("gmp.regeneration_retry", A)),
    }
    before = plan_store.load_state(env["store"], A)
    for name, call in calls.items():
        for n in range(100):
            with Failing(env["store"], monkeypatch, n, False) as failing:
                res = call()
            if name in ("active", "one plan") and failing.hit == f"get {plan_store.SNAPSHOTS}":
                # only the allergy comparison needs the snapshot: the plan is answered, and never as "unchanged"
                assert res.status_code == 200 and res.json()["allergy_check"] == "not_checked", (name, res.text[:200])
                continue
            assert res.status_code == (503 if failing.hit else 200), (name, failing.hit, res.status_code, res.text[:200])
            if failing.hit is None:
                break
        assert n > 0, name                                                       # it does use the storage
    assert plan_store.load_state(env["store"], A) == before
    # this one uses no storage at all
    query = f"duration_days=7&start_date={fx.START.isoformat()}&time_zone=Asia/Bahrain"
    with Failing(env["store"], monkeypatch, 0, False) as failing:
        assert get(f"/gmp/meal-plans/assessment?{query}")().status_code == 200 and failing.hit is None


def test_the_503_answer_and_its_log_line_are_true_and_contain_no_ids(env, client, monkeypatch, caplog):
    """After an unknown outcome the plan may have been stored, so the answer must not say that nothing changed."""
    plan_store_commit, calls = plan_store.commit_state, []

    def commit(store, previous, new):
        plan_store_commit(store, previous, new)
        calls.append(new)
        raise CreateOutcomeUnknown(f"document {new.patient_id}_00000001") from TimeoutError("synthetic")
    with monkeypatch.context() as m, caplog.at_level("WARNING"):
        m.setattr(plan_store, "commit_state", commit)
        res = ask(client, A)
    assert res.status_code == 503 and len(calls) == 1                            # not repeated blindly
    assert "unchanged" not in res.text and "repeat the same request" in res.text
    line = next(x.getMessage() for x in caplog.records if "storage failure" in x.getMessage())
    assert "CreateOutcomeUnknown, cause TimeoutError" in line and A not in line.split("(")[1]
    again = ask(client, A)
    assert again.status_code in (200, 201) and again.json()["plan"]["plan_id"] == calls[0].active_plan_id


def test_storage_failures_refused_logins_and_repeats_are_counted_without_ids(env, client, monkeypatch):
    assert ask(client, A).status_code == 201 and ask(client, A).status_code in (200, 201)
    assert client.get("/gmp/meal-plans/active").status_code == 401
    assert client.post("/gmp/internal/regenerations/run", json={"patient_uid": A}).status_code == 401
    assert critical(env, client, A, 1).status_code == 202
    assert critical(env, client, A, 1).json()["action"] == "duplicate"
    with Failing(env["store"], monkeypatch, 0, False):
        assert ask(client, A, "req-private-1").status_code == 503
    text = metrics.render()
    for part in ('status="401"', 'status="503"', 'action="duplicate"', 'result="regenerated"'):
        assert part in text, part
    for private in (A, "ev-1", "rd-1", "req-", "tok-", "doctor1"):
        assert private not in text, private


# ------------------------------------------------------------------------------------------- the answer is lost
@pytest.fixture
def server(env):
    """The real app behind a real socket on this computer."""
    s = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    t = threading.Thread(target=s.run, daemon=True)
    t.start()
    for _ in range(200):
        if s.started:
            break
        time.sleep(0.05)
    yield s.servers[0].sockets[0].getsockname()[1]
    s.should_exit = True
    t.join(10)


def send(port, body, *, wait):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    c.request("POST", "/gmp/meal-plans", json.dumps(body), {**H(A), "Content-Type": "application/json"})
    if not wait:
        c.close()                                                                # gone before the answer
        return None
    r = c.getresponse()
    out = r.status, json.loads(r.read())
    c.close()
    return out


def test_a_client_that_disconnects_gets_the_same_plan_by_repeating_the_request(env, server):
    body = {"request_id": "req-lost-001", "duration_days": 7, "start_date": fx.START.isoformat(),
            "time_zone": "Asia/Bahrain"}
    send(server, body, wait=False)
    for _ in range(200):                                                         # GMP still finishes the request
        st = plan_store.load_state(env["store"], A)
        if st is not None and st.versions:
            break
        time.sleep(0.05)
    assert len(st.versions) == 1
    for _ in range(3):
        status, data = send(server, body, wait=True)
        assert status in (200, 201) and data["plan"]["plan_id"] == st.active_plan_id
    assert plan_store.load_state(env["store"], A).versions == st.versions


def test_impatient_repeats_while_the_first_request_still_runs_create_one_plan(env, server, monkeypatch):
    started, release, real = threading.Event(), threading.Event(), orchestrator._generate

    def slow(*a, **k):
        started.set()
        assert release.wait(20)
        return real(*a, **k)
    monkeypatch.setattr(orchestrator, "_generate", slow)
    body = {"request_id": "req-slow-001", "duration_days": 7, "start_date": fx.START.isoformat(),
            "time_zone": "Asia/Bahrain"}
    send(server, body, wait=False)                                               # timed out in the client
    assert started.wait(20)
    out = [None] * 3
    threads = [threading.Thread(target=lambda i=i: out.__setitem__(i, send(server, body, wait=True)))
               for i in range(3)]
    for t in threads:
        t.start()
    time.sleep(0.3)
    release.set()
    for t in threads:
        t.join(60)
    st = assert_consistent(env["store"], A)
    assert len(st.versions) == 1
    assert {o[0] for o in out} <= {200, 201, 503}
    assert {o[1]["plan"]["plan_id"] for o in out if o[0] != 503} <= {st.active_plan_id}
    assert send(server, body, wait=True)[1]["plan"]["plan_id"] == st.active_plan_id


# ------------------------------------------------------------------------------------------- everything at once
@pytest.fixture
def connect():
    """How a worker reaches the storage (the Firestore module gives every worker its own client)."""
    return lambda env: env["store"]


@pytest.mark.parametrize("seed", range(4))
def test_plans_replacements_critical_readings_and_clearances_at_the_same_time(env, connect, seed):
    plan = make_plan(env)
    chosen = suitable(env, plan)[1]["chosen"]["assessment_id"]
    who, engine, source = fx.FakeVerifier().verify(f"tok-{A}"), env["engine"]["engine"], env["source"]
    lock, second = threading.Lock(), [0]

    def now():
        with lock:
            second[0] += 1
            return fx.NOW + timedelta(seconds=second[0])

    def new_plan(store, rid):
        return orchestrator.request_plan(store, identity=who, request_id=rid, duration_days=7, start_date=fx.START,
                                         time_zone="Asia/Bahrain", source=source, engine=engine, now=now())

    def replace(store, rid):
        return replacements.confirm(store, identity=who, plan_id=plan["plan_id"], request_id=rid,
                                    assessment_id=chosen, source=source, engine=engine, now=now())

    def reading(store, eid):
        at = now()
        return orchestrator.handle_glucose_event(store, bundle=fx.bundle(A), engine=engine, now=at, event=GlucoseEvent(
            event_id=eid, patient_id=A, reading_id=f"r-{eid}", measured_at=at, classification="critical",
            classification_source="SYNTHETIC"))

    def doctor(store, reference):
        return orchestrator.clear_hold(store, patient_id=A, doctor_uid="doctor1", decision_reference=reference, now=now())

    # two workers send the same request / the same event, as a repeating client and a repeating sender do
    jobs = [(new_plan, "req-mix-1"), (new_plan, "req-mix-1"), (new_plan, "req-mix-2"), (replace, "rep-mix-1"),
            (replace, "rep-mix-1"), (reading, "ev-mix-1"), (reading, "ev-mix-1"), (reading, "ev-mix-2"),
            (reading, "ev-mix-3"), (doctor, "ref-mix-1"), (doctor, "ref-mix-2")]
    rng = random.Random(seed)
    rng.shuffle(jobs)
    waits, start, out = [rng.random() * 0.3 for _ in jobs], threading.Barrier(len(jobs)), [None] * len(jobs)

    def work(i):
        fn, arg = jobs[i]
        try:
            store = connect(env)
            start.wait(30)
            time.sleep(waits[i])
            for _ in range(30):                                                  # senders repeat after a 503
                out[i] = fn(store, arg)
                if out[i].kind != "retryable_failure":
                    return
        except Exception as exc:                                                 # recorded, then asserted on
            out[i] = exc
    threads = [threading.Thread(target=work, args=(i,)) for i in range(len(jobs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    assert not [o for o in out if o is None or isinstance(o, Exception) or o.kind == "retryable_failure"], out

    # whatever the order was: the attempt that is still owed runs once
    late = fx.NOW + timedelta(hours=1)
    for _ in range(3):
        orchestrator.run_pending_regeneration(env["store"], patient_id=A, engine=engine, now=late)
    st = assert_consistent(env["store"], A)
    for (fn, arg), o in zip(jobs, out):
        if fn in (new_plan, replace):                                            # told "generated" = really stored
            assert (o.kind == "generated") == (st.version_for_request(arg) is not None), (arg, o.kind)
        if fn is reading:
            assert st.processed(arg) is not None
    assert all(e.attempt_completed for e in st.episodes)
    history = plan_store.state_history(env["store"], A)
    for a, b in zip(history, history[1:]):
        assert [h.hold_id for h in b.holds][:len(a.holds)] == [h.hold_id for h in a.holds]           # never lost
        if a.active_hold is not None:                                            # no patient change during a hold
            assert not [v for v in b.versions[len(a.versions):] if v.trigger != "critical_glucose_regeneration"]
            if b.active_hold is None:
                assert b.holds[-1].cleared_by == "doctor1"                       # only a doctor ends it
    assert len([o for (fn, _), o in zip(jobs, out) if fn is doctor and o.kind == "cleared"]) == \
        sum(h.cleared_at is not None for h in st.holds)


# ------------------------------------------------------------------- one plan request sent twice, around a hold
# The two copies are interleaved by hooks at exact storage operations: no sleeps and no random timing.
class Twice:
    def __init__(self, env):
        self.env, self.store, self.second = env, env["store"], 0
        self.who = fx.FakeVerifier().verify(f"tok-{A}")

    def now(self):
        self.second += 1
        return fx.NOW + timedelta(seconds=self.second)

    def request(self, rid="req-twice-1"):
        return orchestrator.request_plan(self.store, identity=self.who, request_id=rid, duration_days=7,
                                         start_date=fx.START, time_zone="Asia/Bahrain", source=self.env["source"],
                                         engine=self.env["engine"]["engine"], now=self.now())

    def hold(self):
        for eid in ("ev-twice-1", "ev-twice-2"):                                 # regenerated once, then the hold
            at = self.now()
            orchestrator.handle_glucose_event(
                self.store, bundle=fx.bundle(A), engine=self.env["engine"]["engine"], now=at, event=GlucoseEvent(
                    event_id=eid, patient_id=A, reading_id=f"r-{eid}", measured_at=at, classification="critical",
                    classification_source="SYNTHETIC"))
        assert self.state().active_hold is not None

    def clear(self):
        assert orchestrator.clear_hold(self.store, patient_id=A, doctor_uid="doctor1", decision_reference="ref-twice",
                                       now=self.now()).kind == "cleared"

    def state(self):
        return plan_store.load_state(self.store, A)

    def check(self, *answers):
        """Every copy got the same answer, it is the true one, and it stays the answer."""
        st = assert_consistent(self.store, A)
        stored = st.version_for_request("req-twice-1")
        expected = "on_hold" if stored is None else "generated"
        again = [self.request() for _ in range(2)]
        assert [o.kind for o in (*answers, *again)] == [expected] * (len(answers) + 2)
        if stored is not None:
            assert {o.plan.plan_id for o in (*answers, *again)} == {stored.plan_id}
        assert self.state().versions == st.versions
        assert self.request("req-other-1").kind == "generated"                   # the hold is over for new requests
        return expected


@pytest.fixture
def twice(env):
    make_plan(env)
    return Twice(env)


def once_before(monkeypatch, target, name, when, action):
    """``action`` runs one time, directly before the first matching call of ``target.name``."""
    real, done = getattr(target, name), []

    def call(*a, **k):
        if not done and when(*a, **k):
            done.append(1)
            action()
        return real(*a, **k)
    monkeypatch.setattr(target, name, call)
    return done


def on_hold_record(coll, _id, data, *a, **k):
    return coll == plan_store.REQUESTS and data["outcome"] == "on_hold"


def test_a_copy_that_saw_the_hold_does_not_answer_on_hold_after_its_twin_stored_the_plan(twice, monkeypatch):
    twice.hold()
    twin = []

    def meanwhile():
        twice.clear()
        twin.append(twice.request())
    assert (done := once_before(monkeypatch, twice.store, "create", on_hold_record, meanwhile)) == []
    slow = twice.request()
    assert done and twice.check(slow, twin[0]) == "generated"


@pytest.mark.parametrize("hold_set", ["before the second copy starts", "while the second copy generates"])
def test_a_copy_that_generated_before_the_hold_stores_nothing_after_on_hold_was_answered(twice, monkeypatch, hold_set):
    second = []

    def meanwhile():                                                             # the first copy is about to store
        if hold_set.startswith("before"):
            twice.hold()
        else:
            fetched = once_before(monkeypatch, twice.env["source"], "fetch_bundle", lambda *a: True, twice.hold)
        second.append(twice.request())
        assert hold_set.startswith("before") or fetched
        assert second[0].kind == "on_hold"
        twice.clear()
    done = once_before(monkeypatch, plan_store, "stage_plan", lambda *a: True, meanwhile)
    first = twice.request()
    assert done and twice.check(first, second[0]) == "on_hold"
    assert {o.refusal.reasons[0].code for o in (first, second[0])} == {"generation_on_hold"}


def test_on_hold_met_while_storing_stays_the_answer_after_the_hold_is_cleared(twice, monkeypatch):
    """One copy after the other, without any overlap (GitHub Actions, seed 0): hold set during the first copy's
    generation -> on_hold -> cleared by the doctor -> the second copy arrives."""
    done = once_before(monkeypatch, plan_store, "stage_plan", lambda *a: True, twice.hold)
    first = twice.request()
    assert done and first.kind == "on_hold" and first.extra["hold"].status == "active"
    twice.clear()
    assert twice.check(first, twice.request()) == "on_hold"


def test_a_twin_about_to_store_its_plan_cannot_do_so_after_on_hold_was_answered(twice, monkeypatch):
    """The hold ends while on_hold is being recorded, and the twin has already checked everything: the last moment."""
    twice.hold()
    ready, answered, twin = threading.Event(), threading.Event(), []

    def twin_waits():
        ready.set()
        assert answered.wait(60)

    def meanwhile():
        twice.clear()
        once_before(monkeypatch, twice.store, "create", lambda coll, _id, data, *a, **k:
                    coll == plan_store.STATES and any(v["request_id"] == "req-twice-1" for v in data["versions"]),
                    twin_waits)
        thread.start()
        assert ready.wait(60)
    thread = threading.Thread(target=lambda: twin.append(twice.request()))
    once_before(monkeypatch, twice.store, "create", on_hold_record, meanwhile)
    first = twice.request()
    answered.set()
    thread.join(60)
    twice.check(first, twin[0])


def test_on_hold_is_final_for_its_request_and_repeating_it_stores_nothing(twice):
    twice.hold()
    before = twice.state()
    first = twice.request()
    assert first.kind == "on_hold" and first.extra["hold"] == before.active_hold
    assert twice.request().kind == "on_hold" and twice.state() == before         # the hold blocks, nothing changes
    twice.clear()
    revision = twice.state().revision
    assert [twice.request().kind for _ in range(3)] == ["on_hold"] * 3 and twice.state().revision == revision
    assert twice.check(first) == "on_hold"


@pytest.mark.parametrize("outcome", ["on_hold", "refused"])
def test_a_stored_plan_wins_over_a_record_without_a_plan(twice, outcome):
    """Such records were left behind when a slower copy wrote its answer after its twin had stored the plan."""
    twice.request()
    twice.hold()
    refusal = json.loads(twice.request("req-held-1").refusal.model_dump_json())
    twice.clear()
    rec = plan_store.get_request_record(twice.store, A, "req-twice-1")
    del rec["plan_id"]
    twice.store.set(plan_store.REQUESTS, f"{A}_req-twice-1", {**rec, "outcome": outcome, "refusal": refusal})
    assert twice.check() == "generated"


def test_on_hold_is_only_answered_when_it_could_be_recorded(twice, monkeypatch):
    twice.hold()

    def down():
        raise StoreWriteOutcomeUnknown("synthetic")
    once_before(monkeypatch, twice.store, "create", on_hold_record, down)
    assert twice.request().kind == "retryable_failure"
    first = twice.request()                                                      # the repeated request
    twice.clear()
    assert twice.check(first) == "on_hold"
