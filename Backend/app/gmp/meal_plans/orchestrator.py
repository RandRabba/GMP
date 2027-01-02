"""GMP meal-plan orchestration. Every step has its own outcome; a plan becomes patient-visible only at step 7.

    1 idempotency   the same (patient, request_id) returns the stored outcome (or the plan already committed for it
                    when the outcome record was lost); a different body -> conflict
    2 hold check    an active generation hold refuses new plans (lifecycle refusal, recorded; final for the request
                    id, see _answer_on_hold)
    3 patient data  System Backend bundle (retryable failure if unavailable; never cached, never guessed)
    4 snapshot      auditable, hash-bound PatientDataSnapshot (a retry reuses the stored one)
    5 assessment    dms_ml.meal_plan.assessment (the ML assessment - never re-implemented here); a missing,
                    invalid, contradictory or unapproved requirement -> refusal WITH the structured assessment
      generation    dms_ml.meal_plan.generator (in-process); refusal -> recorded, returned, nothing activated
    6 validation    INDEPENDENT re-validation here (verify_meal_plan) before anything is stored as a plan
    7 storage       day documents + header staged under a per-attempt plan id, then ONE state revision activates
                    the plan (atomic commit; the previous plan becomes 'superseded' in the same revision). One
                    committed plan per request id. A storage failure leaves the previous active plan unchanged.

Glucose events (see lifecycle.py for the precise episode semantics)
    record_glucose_event     fast and durable: ledger check, ONE state revision, ledger entry, inputs for the episode.
                             It never runs generation, so the System Backend's critical-event handling is never
                             delayed by GMP.
    run_pending_regeneration claims the episode's ONE clinical attempt (atomic), runs it and records the outcome.
                             Technical failures release the claim (retryable); clinical outcomes complete it.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ...store import StoreError
from . import lifecycle, plan_store, preferences
from .data_source import SourceInvalid, SourceRejected, SourceUnavailable
from .identity import VerifiedIdentity
from .library import LibraryUnavailable, ml
from .metrics import metrics
from .release_inputs import load_pinned
from .state import GlucoseEvent

logger = logging.getLogger(__name__)
MAX_START_DAYS_AHEAD = 30            # product rule (not clinical): a plan starts today or within 30 days
COMMIT_ATTEMPTS = 3
TECHNICAL = (StoreError, SourceUnavailable, plan_store.PlanUnreadable, LibraryUnavailable)


@dataclass(frozen=True)
class EngineConfig:
    """The pinned generation inputs. In production every one of them must be approved; today none is
    (production_engine_config() returns None for policy and templates), so production requests are refused."""
    data_use: str
    catalogue: object | None
    registry: object | None
    policy: object | None
    slot_mapping: object | None = None      # dms_ml SlotCategoryMapping; None = slots matched on meal type only
    category_rules: object | None = None    # dms_ml CategoryRuleSet (approved cross-category replacement rules)
    target_protocol: object | None = None   # dms_ml TargetProtocol (released): targets calculated from patient data


def _pinned(name: str):
    """A production input from the environment, verified by release_inputs.load_pinned (the same check as the start-up
    preflight). Anything not usable -> None (the request is then refused with the matching reason). Nothing is ever
    loaded unpinned or approved here."""
    import os
    res = load_pinned(name, os.environ)
    if res.problem:
        logger.warning("GMP: pinned production input is not used: %s", res.problem)
    return res.value


def production_engine_config() -> EngineConfig:
    """The ONLY engine configuration the running service builds: data_use is always "production" and only
    production-pinned, production-REGISTERED inputs are accepted (catalogue, template registry, policy - each by path +
    SHA-256 from the environment). Today no catalogue, registry or policy is registered in the ML library, so every
    request is still refused. The slot-category mapping is the approved one. Test configurations exist only through
    test dependency overrides."""
    lib = ml()
    # cross-category replacement rules: only a pinned AND production-registered rule set (none exists today, so every
    # cross-category replacement is refused - fail safe)
    rules = _pinned("category_rules")
    # targets calculated from patient data: only a RELEASED target protocol (pinned by path + SHA-256 and listed in
    # the ML library's release registry). Unset = targets must be entered for each patient.
    protocol = _pinned("target_protocol")
    return EngineConfig(data_use="production", catalogue=_pinned("catalogue"),
                        registry=_pinned("template_registry"), policy=_pinned("policy"),
                        slot_mapping=lib.assessment.APPROVED_SLOT_CATEGORY_MAPPING, category_rules=rules,
                        target_protocol=protocol)


@dataclass
class Outcome:
    kind: str     # generated | refused | on_hold | retryable_failure | source_rejected | conflict | recorded | cleared
    plan: object | None = None
    refusal: object | None = None
    detail: str | None = None
    status: int | None = None
    extra: dict = field(default_factory=dict)


def _fingerprint(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def with_targets(lib, bundle, engine, start: date, duration: int):
    """Entered (submitted) targets win; otherwise, with a released target protocol, the targets are CALCULATED from
    the patient's data for this plan's dates (deterministic, so a replacement re-derives the same set). A refused
    calculation leaves the bundle without targets: the request is then refused with the missing-targets reason."""
    protocol = getattr(engine, "target_protocol", None)
    if protocol is None:
        return bundle
    end = start + timedelta(days=duration - 1)
    calculated, why = lib.target_protocol.with_plan_targets(bundle, protocol, start_date=start, end_date=end,
                                                            data_use=engine.data_use)
    if why is not None:
        metrics.count("gmp_target_calculations_refused_total", reason=why.code)
        logger.info("GMP: targets not calculated (%s)", why.code)
    return calculated


def _refusal(lib, *, request_id, patient_id, now, stage, code, detail, field_name=None):
    C = lib.contracts
    return C.GenerationRefusal(request_id=request_id, patient_id=patient_id, refused_at=now, stage=stage,
                               reasons=(C.RefusalReason(code=code, detail=detail, field=field_name),))


def _generate(lib, store, *, bundle, request_id, patient_id, duration, start, time_zone, trigger, trigger_event_id,
              engine: EngineConfig, now):
    """-> (MealPlan | GenerationRefusal, NutritionalAssessment | None) (steps 4-6).
    Raises StoreError / PlanUnreadable on storage failure."""
    C = lib.contracts
    bundle = preferences.apply(store, with_targets(lib, bundle, engine, start, duration))
    snapshot = plan_store.save_snapshot(store, C.make_snapshot(bundle, request_id=request_id, created_at=now))
    try:
        assessment, request = lib.assessment.assess_plan_request(
            bundle, request_id=request_id, duration_days=duration, start_date=start, time_zone=time_zone,
            data_use=engine.data_use, policy=engine.policy, now=now, trigger=trigger,
            trigger_event_id=trigger_event_id, slot_mapping=getattr(engine, "slot_mapping", None))
    except ValueError:
        return _refusal(lib, request_id=request_id, patient_id=patient_id, now=now, stage="request",
                        code="targets_invalid", detail="the request or the target slots are not valid"), None
    if not assessment.proceed:
        return lib.assessment.refusal_from_assessment(assessment, request, now), assessment
    for name, code, stage in (("catalogue", "catalogue_not_approved", "catalogue"),
                              ("registry", "templates_not_approved", "templates")):
        if getattr(engine, name) is None:
            return _refusal(lib, request_id=request_id, patient_id=patient_id, now=now, stage=stage, code=code,
                            field_name=name, detail=f"no approved {name} is configured for {engine.data_use} use"), \
                assessment
    plan_id = f"mp-{request_id}-{uuid.uuid4().hex[:10]}"           # unique per attempt: retries never collide
    result = lib.generator.generate_meal_plan(request=request, snapshot=snapshot, catalogue=engine.catalogue,
                                              registry=engine.registry, policy=engine.policy, now=now,
                                              plan_id=plan_id)
    if isinstance(result, C.GenerationRefusal):
        return result, assessment
    report = lib.validator.verify_meal_plan(result, request=request, snapshot=snapshot, catalogue=engine.catalogue,
                                            registry=engine.registry, policy=engine.policy, validated_at=now)
    if not report.passed or report.plan_content_sha256 != result.validation.plan_content_sha256:
        failed = report.failed or (C.ValidationCheck(check_id="V18_completeness", passed=False, failures=1,
                                                     detail="report mismatch"),)
        return C.GenerationRefusal(request_id=request_id, patient_id=patient_id, refused_at=now, stage="validation",
                                   reasons=(C.RefusalReason(code="validation_failed", field="plan",
                                                            detail="backend re-validation failed"),),
                                   failed_checks=failed), assessment
    return result, assessment


def _commit(store, patient_id, now, change):
    """Apply ``change`` to the latest state and commit it (compare-and-set), reloading on conflicts."""
    for _ in range(COMMIT_ATTEMPTS):
        state = plan_store.load_or_new_state(store, patient_id, now)
        new = change(state)
        try:
            return plan_store.commit_state(store, state, new)
        except plan_store.StateConflict:
            continue
    return None


def _record_outcome(store, uid, request_id, record) -> None:
    """The plan or refusal is already final; a lost outcome record is recovered from the state on retry."""
    try:
        plan_store.put_request_record(store, uid, request_id, record)
    except StoreError as exc:
        logger.warning("GMP: request outcome record not written (%s); recoverable on retry", type(exc).__name__)


def _already_stored(store, uid, request_id, fp, state, during: str) -> Outcome | None:
    """The answer of a request whose plan is stored in ``state``: committed earlier, or just now by the same request
    sent twice."""
    committed = state.version_for_request(request_id) if state is not None else None
    if committed is None:
        return None
    _record_outcome(store, uid, request_id, {"fingerprint": fp, "outcome": "generated", "plan_id": committed.plan_id})
    try:
        return Outcome("generated", plan=plan_store.visible_plan(store, state, committed.plan_id),
                       extra={"replayed": True})
    except (StoreError, plan_store.PlanUnreadable) as exc:
        return _storage_failure(exc, during)


class _AnsweredMeanwhile(Exception):
    """The same request, sent twice: the other copy was already answered without a plan."""

    def __init__(self, record: dict):
        super().__init__("this request was already answered")
        self.record = record


class _AnotherPlanIsActive(Exception):
    """The plan to renew was replaced while the new one was being made."""


def _hold_refusal(lib, request_id, uid, now):
    return _refusal(lib, request_id=request_id, patient_id=uid, now=now, stage="lifecycle", code="generation_on_hold",
                    field_name="hold", detail="plan generation is paused until a doctor evaluates and clears it")


def _answer_on_hold(lib, store, uid, request_id, fp, now, rec=None) -> Outcome:
    """Answer "on_hold" only when no plan is, or can still be, stored for this request id.

    The same request may be sent twice, and the hold may be cleared while this copy answers; the other copy could
    then store a plan. So the order is: (1) record the answer; (2) look at the state again. A copy reads the record
    after loading the state it builds on (``activate``), so a copy that missed the record builds on the state seen in
    (2) or an older one. It cannot commit if that state has a hold or has moved on. Otherwise an unchanged revision is
    committed, which makes that copy decide again - or its plan was stored first, and is then the answer."""
    try:
        if rec is None:
            rec = plan_store.put_request_record(store, uid, request_id, {
                "fingerprint": fp, "outcome": "on_hold",
                "refusal": json.loads(_hold_refusal(lib, request_id, uid, now).model_dump_json())})
        if rec.get("fingerprint") != fp:
            return Outcome("conflict", detail="this request id was used with different content", status=409)
        if rec["outcome"] != "on_hold" or rec.get("settled"):
            return _replay(lib, store, uid, rec)
        state = _commit(store, uid, now, lambda st: st if st.active_hold is not None
                        or st.version_for_request(request_id) is not None else lifecycle.unchanged_revision(st, now))
    except (StoreError, plan_store.PlanUnreadable) as exc:
        return _storage_failure(exc, "plan request during a hold")
    if state is None:
        return Outcome("retryable_failure", detail="concurrent updates; try again", status=503)
    stored = _already_stored(store, uid, request_id, fp, state, "repeated plan request")
    if stored is not None:
        return stored
    try:
        plan_store.settle_request_record(store, uid, request_id, rec)
    except StoreError as exc:                             # the answer is final; a repeat only checks it once more
        logger.warning("GMP: request record not marked as final (%s)", type(exc).__name__)
    return Outcome("on_hold", refusal=lib.contracts.GenerationRefusal.model_validate(rec["refusal"]),
                   extra={"hold": state.active_hold})


def request_plan(store, *, identity: VerifiedIdentity, request_id: str, duration_days: int, start_date: date,
                 time_zone: str, source, engine: EngineConfig, now: datetime, renews: str | None = None) -> Outcome:
    """``renews``: the plan that the new one takes the place of (renew_for_allergies); it must still be the active one."""
    lib = ml()
    uid = identity.uid
    body = {"request_id": request_id, "duration_days": duration_days, "start_date": start_date.isoformat(),
            "time_zone": time_zone}
    if renews is not None:                                # not the date: a repeat on the next day is the same request
        body = {"request_id": request_id, "renews": renews}
    fp = _fingerprint(body)
    # 1 idempotency -----------------------------------------------------------------------------------------------
    try:
        rec = plan_store.get_request_record(store, uid, request_id)
        state = plan_store.load_or_new_state(store, uid, now)
    except StoreError:
        return Outcome("retryable_failure", detail="storage unavailable", status=503)
    if rec is not None and rec.get("fingerprint") != fp:
        return Outcome("conflict", detail="this request id was used with different content", status=409)
    if rec is None or rec["outcome"] != "generated":      # outcome record lost, or written by a slower copy
        stored = _already_stored(store, uid, request_id, fp, state, "repeated plan request")
        if stored is not None:
            return stored
    if rec is not None:
        if rec["outcome"] == "on_hold":
            return _answer_on_hold(lib, store, uid, request_id, fp, now, rec)
        try:
            return _replay(lib, store, uid, rec)
        except (StoreError, plan_store.PlanUnreadable) as exc:
            return _storage_failure(exc, "repeated plan request")
    try:
        today = now.astimezone(ZoneInfo(time_zone)).date()
    except (ZoneInfoNotFoundError, ValueError, OSError):   # OSError: Python 3.12, a name that is a folder ("Asia")
        return Outcome("refused", refusal=_refusal(lib, request_id=request_id, patient_id=uid, now=now,
                                                   stage="request", code="targets_invalid",
                                                   detail="unknown time zone"), status=422)
    if not (today <= start_date <= today + timedelta(days=MAX_START_DAYS_AHEAD)):
        return Outcome("refused", refusal=_refusal(lib, request_id=request_id, patient_id=uid, now=now,
                                                   stage="request", code="targets_invalid",
                                                   detail="the plan must start today or within 30 days"),
                       status=422)
    # 2 hold ------------------------------------------------------------------------------------------------------
    if state.active_hold is not None:
        return _answer_on_hold(lib, store, uid, request_id, fp, now)
    if plan_store.history_full(state):
        return _history_full()
    # 3 patient data ----------------------------------------------------------------------------------------------
    try:
        bundle = source.fetch_bundle(identity)
    except SourceUnavailable as exc:
        return Outcome("retryable_failure", detail=str(exc), status=503)
    except SourceRejected as exc:
        return Outcome("source_rejected", detail=str(exc), status=403 if exc.status in (401, 403) else 404)
    except SourceInvalid as exc:
        return Outcome("retryable_failure", detail=f"patient data invalid: {exc}", status=502)
    if bundle.patient_id != uid:
        return Outcome("retryable_failure", detail="patient data belong to another patient", status=502)
    # 4-7 ---------------------------------------------------------------------------------------------------------
    try:
        result, assessment = _generate(lib, store, bundle=bundle, request_id=request_id, patient_id=uid,
                                       duration=duration_days, start=start_date, time_zone=time_zone,
                                       trigger="patient_request", trigger_event_id=None, engine=engine, now=now)
        if isinstance(result, lib.contracts.GenerationRefusal):
            stored = _already_stored(store, uid, request_id, fp, plan_store.load_state(store, uid),
                                     "repeated plan request")
            if stored is not None:                        # the same request, sent twice: the faster copy has a plan
                return stored
            _record_outcome(store, uid, request_id, {"fingerprint": fp, "outcome": "refused",
                                                     "refusal": json.loads(result.model_dump_json())})
            return Outcome("refused", refusal=result,
                           extra={"assessment": assessment} if assessment is not None and not assessment.proceed
                           else {})
        plan_store.stage_plan(store, result)

        def activate(st):
            if st.version_for_request(request_id) is not None:   # a concurrent attempt of this request won
                return st
            answered = plan_store.get_request_record(store, uid, request_id)     # after loading st: _answer_on_hold
            if answered is not None and answered["outcome"] == "on_hold":
                raise _AnsweredMeanwhile(answered)
            if renews is not None and st.active_plan_id != renews:
                raise _AnotherPlanIsActive
            return lifecycle.activate_plan(st, lifecycle.next_version(
                st, plan=result, trigger="patient_request", trigger_event_id=None, now=now), now)
        final = _commit(store, uid, now, activate)
        if final is None:
            return Outcome("retryable_failure", detail="concurrent updates; try again", status=503)
        winner = final.version_for_request(request_id)
        plan = result if winner.plan_id == result.plan_id else plan_store.visible_plan(store, final, winner.plan_id)
    except (StoreError, plan_store.PlanUnreadable) as exc:
        return _storage_failure(exc, "plan generation")
    except _AnsweredMeanwhile as exc:
        return _answer_on_hold(lib, store, uid, request_id, fp, now, exc.record)
    except _AnotherPlanIsActive:
        return Outcome("conflict", detail="another plan is active now", status=409)
    except lifecycle.LifecycleError:                   # a hold was set while generating
        return _answer_on_hold(lib, store, uid, request_id, fp, now)
    _record_outcome(store, uid, request_id, {"fingerprint": fp, "outcome": "generated", "plan_id": winner.plan_id})
    return Outcome("generated", plan=plan)


def _history_full() -> Outcome:
    """503: the plan stays as it is. Only the operators can make room (FIRESTORE.md, "Size of a patient's record")."""
    logger.error("GMP: a patient's plan history is full; no new plan was made. See FIRESTORE.md")
    return Outcome("history_full", detail="your plan history is full; no new plan can be made until support has "
                                          "archived old plans", status=503)


def _storage_failure(exc: Exception, during: str) -> Outcome:
    """503. The answer does not say whether something was stored (after an unknown write outcome GMP cannot know);
    repeating the SAME request id returns the stored plan or completes the request. The log names the error classes
    only: messages can contain document ids."""
    logger.warning("GMP: storage failure during %s (%s, cause %s)", during, type(exc).__name__,
                   type(exc.__cause__).__name__)
    return Outcome("retryable_failure", detail="storage unavailable; repeat the same request to get its result",
                   status=503)


def _replay(lib, store, uid, rec) -> Outcome:
    if rec["outcome"] == "generated":
        state = plan_store.load_state(store, uid)
        plan = plan_store.visible_plan(store, state, rec["plan_id"]) if state else None
        return Outcome("generated", plan=plan, extra={"replayed": True})
    refusal = lib.contracts.GenerationRefusal.model_validate(rec["refusal"])
    return Outcome("on_hold" if rec["outcome"] == "on_hold" else "refused", refusal=refusal,
                   extra={"replayed": True})


# ---------------------------------------------------------------------------------------------- glucose events
def record_glucose_event(store, *, event: GlucoseEvent, bundle, now: datetime) -> Outcome:
    """Durably record one authoritative classification. Never generates. extra['runnable'] tells the caller whether
    the patient's open episode owes its regeneration attempt (to be run by run_pending_regeneration)."""
    if bundle is not None and bundle.patient_id != event.patient_id:
        return Outcome("source_rejected", detail="the bundle belongs to another patient", status=422)
    try:
        if plan_store.event_seen(store, event.patient_id, event.event_id):
            action, state = "duplicate", plan_store.load_state(store, event.patient_id)
        else:
            box = {}

            def change(st):
                new, act = lifecycle.on_glucose_event(st, event, now)
                box["action"] = act
                return new
            state = _commit(store, event.patient_id, now, change)
            if state is None:
                return Outcome("retryable_failure", detail="concurrent updates; resend the event", status=503)
            action = box["action"]
            # a resend after a lost ledger write is a "duplicate" for the state: the ledger keeps the real outcome
            done = state.processed(event.event_id)
            plan_store.record_event(store, event.patient_id, event.event_id, done.outcome if done else action,
                                    done.at if done else now, event)
        ep = state.open_episode if state else None
        if bundle is not None and ep is not None and not ep.attempt_completed:
            plan_store.put_regeneration_inputs(store, ep.episode_id, event.patient_id, bundle)
    except StoreError:
        return Outcome("retryable_failure", detail="storage unavailable; resend the event", status=503)
    runnable = lifecycle.attempt_runnable(ep, now)
    return Outcome("recorded", detail=action, extra={"action": action, "runnable": runnable})


def run_pending_regeneration(store, *, patient_id: str, engine: EngineConfig, now: datetime) -> Outcome:
    """Claim and run the open episode's ONE clinical regeneration attempt (if it is owed and unclaimed)."""
    lib = ml()
    claim_id = f"claim-{uuid.uuid4().hex[:16]}"
    box = {}

    def claim(st):
        ep = st.open_episode
        if not lifecycle.attempt_runnable(ep, now):
            box["episode"] = None
            return st
        box["episode"] = ep.episode_id
        return lifecycle.claim_attempt(st, ep.episode_id, claim_id, now)
    try:
        state = _commit(store, patient_id, now, claim)
    except StoreError:
        return Outcome("retryable_failure", detail="storage unavailable", status=503)
    episode_id = box.get("episode")
    if state is None or episode_id is None:
        return Outcome("recorded", detail="nothing to run", extra={"action": "nothing_to_run"})
    episode = next(e for e in state.episodes if e.episode_id == episode_id)

    def finish(outcome, **kw):
        return _commit(store, patient_id, now, lambda st: lifecycle.complete_attempt(
            st, episode_id, claim_id, outcome, now, **kw))

    def technical(error):
        try:
            _commit(store, patient_id, now, lambda st: lifecycle.technical_failure(st, episode_id, claim_id, now,
                                                                                  error))
        except (StoreError, lifecycle.LifecycleError):
            logger.warning("GMP: technical failure not recorded; the claim expires after its lease")
        return Outcome("retryable_failure", detail=f"technical failure: {error}", status=503,
                       extra={"action": "technical_failure"})
    try:
        active = state.active_version
        if active is None:
            finish("not_applicable", detail="no active plan to regenerate")
            return Outcome("recorded", detail="regeneration_not_applicable",
                           extra={"action": "regeneration_not_applicable"})
        bundle = plan_store.get_regeneration_inputs(store, episode_id, patient_id)
        if bundle is None:
            return technical("no patient data delivered for this episode yet")
        current = plan_store.load_plan(store, active.plan_id, patient_id)
        start = now.astimezone(ZoneInfo(current.time_zone)).date()
        result, _ = _generate(lib, store, bundle=bundle, request_id=episode.regeneration_request_id,
                           patient_id=patient_id, duration=current.duration_days, start=start,
                           time_zone=current.time_zone, trigger="critical_glucose_regeneration",
                           trigger_event_id=episode.opened_by_event, engine=engine, now=now)
        if isinstance(result, lib.contracts.GenerationRefusal):
            codes = ",".join(r.code for r in result.reasons)[:250]
            finish("refused", detail=f"refused: {codes}")
            return Outcome("refused", refusal=result, extra={"action": "regeneration_refused"})
        plan_store.stage_plan(store, result)
        done = _commit(store, patient_id, now, lambda st: lifecycle.complete_attempt(
            st, episode_id, claim_id, "succeeded", now,
            plan_version=lifecycle.next_version(st, plan=result, trigger="critical_glucose_regeneration",
                                                trigger_event_id=episode.opened_by_event, now=now)))
        if done is None:
            return technical("commit conflict")
        return Outcome("generated", plan=result, extra={"action": "regenerated"})
    except TECHNICAL as exc:
        return technical(type(exc).__name__)
    except lifecycle.LifecycleError as exc:            # the claim was lost (lease expired and taken over)
        return Outcome("recorded", detail=str(exc), extra={"action": "claim_lost"})


def handle_glucose_event(store, *, event: GlucoseEvent, bundle, engine: EngineConfig, now: datetime) -> Outcome:
    """Record the event and, when an attempt is owed, run it synchronously (used by operations tooling and tests;
    the HTTP endpoint records synchronously and runs the attempt in the background)."""
    rec = record_glucose_event(store, event=event, bundle=bundle, now=now)
    if rec.kind != "recorded" or not rec.extra.get("runnable"):
        return rec
    return run_pending_regeneration(store, patient_id=event.patient_id, engine=engine, now=now)


def clear_hold(store, *, patient_id: str, doctor_uid: str, decision_reference: str, now: datetime) -> Outcome:
    try:
        state = _commit(store, patient_id, now, lambda st: lifecycle.clear_hold(
            st, doctor_uid=doctor_uid, decision_reference=decision_reference, now=now))
    except lifecycle.LifecycleError as exc:
        return Outcome("conflict", detail=str(exc), status=409)
    except StoreError:
        return Outcome("retryable_failure", detail="storage unavailable", status=503)
    if state is None:
        return Outcome("retryable_failure", detail="concurrent updates; try again", status=503)
    return Outcome("cleared", extra={"state": state})


# ------------------------------------------------------------------------------------ allergies since the plan was made
def allergy_check(store, *, identity: VerifiedIdentity, plan, source) -> str:
    """Have the patient's allergies changed since ``plan`` was made? "unchanged", "changed" or "not_checked".

    The current information is compared with the snapshot this plan was made from (a meal replacement stores its own).
    Any difference counts, in either direction; no food is judged and nothing is stored. When either side cannot be read
    the answer is "not_checked", never "unchanged"."""
    try:
        snapshot = plan_store.load_snapshot(store, plan.metadata.snapshot_id)
        if snapshot is None or snapshot.patient_id != identity.uid \
                or snapshot.bundle_sha256 != plan.metadata.snapshot_sha256:
            return "not_checked"
        current = source.fetch_bundle(identity)
    except (*TECHNICAL, SourceRejected, SourceInvalid, ValueError):          # ValueError: an unreadable snapshot
        return "not_checked"
    if current.patient_id != identity.uid:
        return "not_checked"
    then, now = ((a.status, a.confirmed_none, frozenset(a.allergens))
                 for a in (snapshot.bundle.allergies, current.allergies))
    return "unchanged" if then == now else "changed"


def renew_for_allergies(store, *, identity: VerifiedIdentity, request_id: str, plan_id: str, source, engine: EngineConfig,
                        now: datetime) -> Outcome:
    """A new plan of the same length from today, because the patient's allergies changed since ``plan_id`` was made.

    The same steps as request_plan, with the patient's CURRENT data. Only the active plan can be renewed, and only after a
    change. When no valid plan is found nothing is activated: the old plan stays stored and its allergy_check "changed"."""
    try:
        state = plan_store.load_state(store, identity.uid)
        plan = plan_store.visible_plan(store, state, plan_id) if state is not None else None
        if plan is None:
            return Outcome("not_found", detail="No such meal plan", status=404)
        answered = state.version_for_request(request_id) is not None \
            or plan_store.get_request_record(store, identity.uid, request_id) is not None
    except (StoreError, plan_store.PlanUnreadable) as exc:
        return _storage_failure(exc, "plan renewal")
    if not answered:                                      # a repeated request gets its stored answer from request_plan
        if state.active_plan_id != plan_id:
            return Outcome("conflict", detail="another plan is active now", status=409)
        check = allergy_check(store, identity=identity, plan=plan, source=source)
        if check == "unchanged":
            return Outcome("conflict", detail="the allergies have not changed since this plan was made", status=409)
        if check != "changed":
            return Outcome("retryable_failure", detail="the allergies cannot be checked right now", status=503)
    return request_plan(store, identity=identity, request_id=request_id, duration_days=plan.duration_days,
                        start_date=now.astimezone(ZoneInfo(plan.time_zone)).date(), time_zone=plan.time_zone,
                        source=source, engine=engine, now=now, renews=plan_id)


def missing_meals(refusal) -> list[str]:
    """The meal types for which a refused request found no, or not enough, allowed meals; empty for every other reason."""
    slots = [s for r in refusal.reasons if r.code in ("no_candidate_for_slot", "no_valid_day")
             and (r.field or "").startswith("slot.") for s in r.field.removeprefix("slot.").split("+")]
    return list(dict.fromkeys(s.split("_")[0] for s in slots))


# ------------------------------------------------------------------------------------------- assessment only
def assess_for_patient(*, identity: VerifiedIdentity, duration_days: int, start_date: date, time_zone: str, source,
                       engine: EngineConfig, now: datetime) -> Outcome:
    """The ML assessment of the patient's CURRENT data for a plan request (read only: nothing is stored)."""
    lib = ml()
    try:
        bundle = source.fetch_bundle(identity)
    except SourceUnavailable as exc:
        return Outcome("retryable_failure", detail=str(exc), status=503)
    except SourceRejected as exc:
        return Outcome("source_rejected", detail=str(exc), status=403 if exc.status in (401, 403) else 404)
    except SourceInvalid as exc:
        return Outcome("retryable_failure", detail=f"patient data invalid: {exc}", status=502)
    if bundle.patient_id != identity.uid:
        return Outcome("retryable_failure", detail="patient data belong to another patient", status=502)
    return _assessed(lib, bundle, duration_days, start_date, time_zone, engine, now)


def assess_snapshot_for_clinician(store, *, patient_id: str, duration_days: int, start_date: date, time_zone: str,
                                  engine: EngineConfig, now: datetime) -> Outcome:
    """INTERNAL: no route exposes this, and doctors have no access to it (scope decision D1). The ML assessment of the
    patient's LATEST stored snapshot (the data of their last plan request). No live patient data are fetched (the System Backend serves those only to the patient), nothing is
    stored, nothing is approved."""
    lib = ml()
    try:
        snap = plan_store.latest_snapshot(store, patient_id)
    except StoreError:
        return Outcome("retryable_failure", detail="storage unavailable", status=503)
    if snap is None:
        return Outcome("not_found", detail="no patient data snapshot yet (the patient has not requested a plan)",
                       status=404)
    out = _assessed(lib, snap.bundle, duration_days, start_date, time_zone, engine, now)
    out.extra["snapshot"] = {"snapshot_id": snap.snapshot_id, "taken_at": snap.created_at.isoformat(),
                             "data_generated_at": snap.bundle.generated_at.isoformat()}
    return out


def _assessed(lib, bundle, duration_days, start_date, time_zone, engine, now) -> Outcome:
    if start_date > date.max - timedelta(days=duration_days):          # the plan would end after the last possible date
        return Outcome("invalid_request", detail="the duration, start date or time zone is not valid", status=422)
    bundle = with_targets(lib, bundle, engine, start_date, duration_days)
    try:
        assessment, _ = lib.assessment.assess_plan_request(
            bundle, request_id=f"assess-{uuid.uuid4().hex[:16]}", duration_days=duration_days, start_date=start_date,
            time_zone=time_zone, data_use=engine.data_use, policy=engine.policy, now=now,
            slot_mapping=getattr(engine, "slot_mapping", None))
    except ValueError:
        return Outcome("invalid_request", detail="the duration, start date or time zone is not valid", status=422)
    return Outcome("assessed", extra={"assessment": assessment})
