"""Long random histories of one patient's plans, over the HTTP routes, compared step by step with a SEPARATE small model
written from the documented rules (lifecycle.py, scope decisions D1 and D2). The model shares no code with the service.
SYNTHETIC patients, plans and readings; TEST DOUBLES for sign-in, patient data and the doctor's link."""
from __future__ import annotations

import random
from datetime import timedelta

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from app.gmp.meal_plans import backup, plan_store  # noqa: E402
from app.store import SqliteStore  # noqa: E402
from test_gmp_meal_plans import A, B, H, body, env, event, make_plan, tick  # noqa: E402,F401


class Model:
    """What the rules say: numbered plans, one episode with ONE owed regeneration, a hold, the last clearance."""

    def __init__(self):
        self.plans, self.episode, self.hold, self.holds, self.cleared_at = [], None, False, 0, None
        self.seen, self.requests, self.failures, self.inputs = {}, {}, 0, False

    def reading(self, eid, kind, measured, now, with_data):
        """-> the action the service must report. The owed regeneration runs after every accepted delivery."""
        if eid in self.seen:
            action = "duplicate"
        else:
            action = self.seen[eid] = self._judge(kind, measured, now)
        if self.episode == "owed":
            self.inputs = self.inputs or with_data
            if not self.plans:
                self.episode = now                                                # nothing to regenerate: attempt used
            elif self.inputs:
                self.plans.append("critical_glucose_regeneration")
                self.episode = now
            else:
                self.failures += 1                                                # no data yet: owed again, 5 times
                self.episode = now if self.failures == 5 else "owed"
        return action

    def _judge(self, kind, measured, now):
        if self.hold:
            return "recorded_during_hold"
        if kind == "critical" and self.cleared_at and measured < self.cleared_at:
            return "late_reading"
        if self.episode is None:
            if kind != "critical":
                return "recorded"
            self.episode, self.failures, self.inputs = "owed", 0, False
            return "episode_opened"
        if self.episode == "owed":
            return "already_regenerating" if kind == "critical" else "recorded"
        if measured <= self.episode:                                              # not after the one regeneration
            return "late_reading"
        if kind == "critical":
            self.hold, self.holds = True, self.holds + 1
            return "hold_set"
        if kind == "unclassified":
            return "recorded"
        self.episode = None
        return "episode_resolved"


STEPS = 40
EVERYTHING = {"request repeated", "plan refused on hold", "outage", "hold cleared", "meal replaced",
              "replacement refused", "plan regenerated", "duplicate", "recorded", "recorded_during_hold",
              "already_regenerating", "late_reading", "episode_opened", "episode_resolved", "hold_set",
              "late reading after a clearance", "regeneration given up", "offer just expired"}


#: seed -> what that history does not reach. Together the histories reach everything (checked below).
HISTORIES = {
    0: {"already_regenerating", "episode_resolved", "meal replaced", "plan regenerated",
        "regeneration given up", "request repeated"},
    2: {"hold cleared", "hold_set", "late reading after a clearance", "offer just expired",
        "plan refused on hold", "recorded_during_hold"},
    17: {"already_regenerating", "late reading after a clearance", "late_reading", "regeneration given up"},
    31: {"episode_resolved", "offer just expired", "plan refused on hold", "plan regenerated"},
}


def test_the_histories_together_reach_every_kind_of_event():
    assert set.intersection(*HISTORIES.values()) == set()


@pytest.mark.parametrize("seed", HISTORIES)
def test_a_random_history_follows_the_documented_rules(env, monkeypatch, seed):                      # noqa: F811
    monkeypatch.setenv("DMS_GMP_RATE_LIMITS", "off")
    rnd, m, c = random.Random(seed), Model(), env["client"]
    offers, ids, reached = [], [], set()
    other = make_plan(env, uid=B, rid="req-other-1")

    def read(url, uid=A):
        res = c.get(url, headers=H(uid))
        return res.status_code, res.json()

    for n in range(STEPS):
        step = rnd.choices(("plan", "repeat", "reading", "again", "clear", "stranger", "offer", "confirm", "outage"),
                           (3, 2, 9, 2, 3, 1, 3, 3, 1))[0]
        now = tick(env)
        if step in ("plan", "repeat", "outage"):
            rid = rnd.choice(list(m.requests)) if step == "repeat" and m.requests else f"req-r{n:06d}"
            env["source"].unavailable = step == "outage"
            res = c.post("/gmp/meal-plans", json=body(rid), headers=H(A))
            env["source"].unavailable = False
            if rid in m.requests:                                        # the same answer again, nothing new
                code, plan_id = m.requests[rid]
                reached.add("request repeated")
                assert (res.status_code, (res.json().get("plan") or {}).get("plan_id")) == (code, plan_id)
            elif m.hold:
                assert res.status_code == 409 and res.json()["status"] == "on_hold"
                reached.add("plan refused on hold")
                m.requests[rid] = (409, None)
            elif step == "outage":
                assert res.status_code == 503
                reached.add("outage")
            else:
                assert res.status_code == 201 and res.json()["plan"]["validation"]["passed"]
                m.plans.append("patient_request")
                m.requests[rid] = (200, res.json()["plan"]["plan_id"])
        elif step in ("reading", "again"):
            eid = rnd.choice(list(m.seen)) if step == "again" and m.seen else f"ev-{n}"
            kind = rnd.choice(("critical", "critical", "normal", "abnormal_controlled", "unclassified"))
            at = now + timedelta(minutes=1)                                       # event() moves the clock itself
            measured = at - timedelta(seconds=rnd.choice((0, 10, 10, 90, 300, 1500)))
            with_data = rnd.random() < 0.3
            res = event(env, eid, kind, with_bundle=with_data, measured=measured)
            failures = m.failures
            action = m.reading(eid, kind, measured, at, with_data)
            reached.add(action)
            if action == "late_reading" and m.episode is None:
                reached.add("late reading after a clearance")
            if m.failures == 5 and failures == 4:
                reached.add("regeneration given up")
            assert (res.status_code, res.json()["action"]) == (202, action)
        elif step == "stranger":
            res = c.post("/gmp/meal-plans/holds/clear", headers=H(rnd.choice((A, B, "doctor2"))),
                         json={"patient_uid": A, "decision_reference": "SYNTHETIC"})
            assert res.status_code == 403
        elif step == "clear":
            res = c.post("/gmp/meal-plans/holds/clear", headers=H("doctor1"),
                         json={"patient_uid": A, "decision_reference": "SYNTHETIC"})
            assert res.status_code == (200 if m.hold else 409)
            if m.hold:
                m.hold, m.episode, m.cleared_at = False, None, now
                reached.add("hold cleared")
        elif step == "offer" and ids:
            plan_id = rnd.choice(ids[-2:])
            res = c.post(f"/gmp/meal-plans/{plan_id}/replacements/options", headers=H(A),
                         json={"day_index": rnd.randint(1, 7), "slot_id": rnd.choice(("breakfast", "lunch", "dinner"))})
            assert res.status_code == (409 if m.hold or plan_id != ids[-1] else 200)
            if res.status_code == 200:
                offers += [(plan_id, o["assessment_id"], now) for o in res.json()["alternatives"]]
        elif step == "confirm" and offers:
            plan_id, assessment, at = rnd.choice(offers[-6:])
            res = c.post(f"/gmp/meal-plans/{plan_id}/replacements", headers=H(A),
                         json={"request_id": f"swap-{n:06d}", "assessment_id": assessment})
            if plan_id == ids[-1] and not m.hold and now < at + timedelta(minutes=5):
                assert res.status_code == 201, res.text
                m.plans.append("patient_meal_replacement")
                reached.add("meal replaced")
                old = {(d["day_index"], s["slot_id"]): s["meal"]["items"] for d in current["days"] for s in d["slots"]}
                new = {(d["day_index"], s["slot_id"]): s["meal"]["items"] for d in res.json()["plan"]["days"]
                       for s in d["slots"]}
                assert old.keys() == new.keys() and sum(old[k] != new[k] for k in old) == 1
            else:
                assert (res.status_code, res.json()["status"]) == (200, "refused")
                reached.add("replacement refused")
                if plan_id == ids[-1] and not m.hold and now < at + timedelta(minutes=8):
                    reached.add("offer just expired")

        # after every step: what the patient and the doctor see is what the rules say
        code, history = read("/gmp/meal-plans/history")
        versions = history["versions"][::-1]
        assert code == 200 and [v["trigger"] for v in versions] == m.plans
        assert [v["status"] for v in versions] == ["superseded"] * (len(m.plans) - 1) + ["active"] * bool(m.plans)
        assert [v["plan_id"] for v in versions][:len(ids)] == ids                              # nothing is rewritten
        ids = [v["plan_id"] for v in versions]
        code, active = read("/gmp/meal-plans/active")
        assert code == (200 if ids else 404)
        if ids:
            current = active["plan"]
            assert current["plan_id"] == ids[-1] and (active["hold"] is not None) is m.hold
        doctor = c.get(f"/gmp/clinician/patients/{A}/hold", headers=H("doctor1")).json()
        assert doctor["doctor_evaluation_required"] is m.hold and len(doctor["holds"]) == m.holds
        assert (doctor["open_episode"] is not None) is (m.episode is not None)

    if "critical_glucose_regeneration" in m.plans:
        reached.add("plan regenerated")
    assert reached == EVERYTHING - HISTORIES[seed]
    assert read("/gmp/meal-plans/active", B)[1]["plan"] == other                 # the other patient saw none of this
    for plan_id in ids:                                                                  # every old plan is readable
        assert read(f"/gmp/meal-plans/{plan_id}")[0] == 200 and read(f"/gmp/meal-plans/{plan_id}", B)[0] == 404
    copy = SqliteStore(":memory:")
    assert backup.restore(copy, backup.export_lines(env["store"]))["conflicts"] == []
    assert plan_store.load_state(copy, A) == plan_store.load_state(env["store"], A)
