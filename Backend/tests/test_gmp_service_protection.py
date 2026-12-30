"""Protection of the running service: an outage of Google's signing certificates, oversized requests, the preview's rate
limit, malformed input, and the first requests after a start. SYNTHETIC data and TEST DOUBLES only; no network."""
from __future__ import annotations

import asyncio
import json
import threading
import time
import types

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from app import store as store_module  # noqa: E402
from app.body_limit import BodyLimit  # noqa: E402
from app.gmp.meal_plans import identity as identity_module  # noqa: E402
from app.gmp.meal_plans.identity import (RETRY_SECONDS, FirebaseTokenVerifier, IdentityUnavailable,  # noqa: E402
                                         InvalidIdentity)
from app.gmp.meal_plans.metrics import metrics  # noqa: E402
from app.gmp.meal_plans.rate_limit import SlidingWindowLimiter, parse  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import gmp_meal_plans as r  # noqa: E402
from test_gmp_meal_plans import A, CERT, PROJECT, H, _token, env  # noqa: E402,F401


class Google:
    """Stands in for Google's certificate address."""

    def __init__(self, lifetime=3600.0, wait=0.0):
        self.up, self.certs, self.lifetime, self.wait, self.fetches = True, {"k1": CERT}, lifetime, wait, 0

    def __call__(self):
        self.fetches += 1
        time.sleep(self.wait)
        if not self.up:
            raise IdentityUnavailable("Google signing certificates are unavailable (test)")
        return self.certs, self.lifetime


def _verifier(google, now):
    return FirebaseTokenVerifier(PROJECT, cert_source=google, clock=lambda: now["t"])


@pytest.fixture
def now():
    return {"t": time.time()}


# ------------------------------------------------------------------------------------------- Google's certificates
def test_a_certificate_outage_answers_503_and_never_tells_the_patient_to_sign_in_again(env, now, caplog):  # noqa: F811
    google, token = Google(), _token()
    google.up = False
    verifier = _verifier(google, now)
    app.dependency_overrides[r.get_token_verifier] = lambda: verifier
    before = metrics.render()
    for _ in range(5):
        res = env["client"].get("/gmp/meal-plans/status", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 503 and int(res.headers["Retry-After"]) >= 1
    assert google.fetches == 1                                          # not one attempt per request
    line = 'gmp_requests_total{method="GET",route="/gmp/meal-plans/status",status="503"}'
    count = lambda text: sum(int(x.split()[-1]) for x in text.splitlines() if x.startswith(line))  # noqa: E731
    assert count(metrics.render()) == count(before) + 5                 # the monitor sees the outage
    assert "sign-in cannot be checked" in caplog.text and token not in caplog.text
    google.up, now["t"] = True, now["t"] + RETRY_SECONDS                # it recovers by itself
    res = env["client"].get("/gmp/meal-plans/status", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200


def test_during_an_outage_cached_certificates_still_work_and_expired_ones_do_not(now):
    google = Google(lifetime=600.0)
    v = _verifier(google, now)
    v.verify(_token())
    google.up = False
    now["t"] += 120
    with pytest.raises(IdentityUnavailable):                            # perhaps a new key: it could not be judged
        v.verify(_token(kid="new"))
    assert v.verify(_token()).uid == "uid-123"
    now["t"] += 600
    with pytest.raises(IdentityUnavailable):                            # never verified with an expired certificate
        v.verify(_token())
    assert google.fetches == 3


def test_requests_that_wait_for_a_failing_fetch_do_not_wait_again_one_after_another():
    google = Google(wait=0.3)
    google.up = False
    v, seen = FirebaseTokenVerifier(PROJECT, cert_source=google), []

    def one():
        try:
            v.verify(_token())
        except IdentityUnavailable:
            seen.append(1)
    threads = [threading.Thread(target=one) for _ in range(10)]
    [t.start() for t in threads]
    [t.join(10) for t in threads]
    assert len(seen) == 10 and google.fetches == 1


def test_a_slow_fetch_for_an_unknown_key_does_not_delay_other_patients(now):
    google = Google()
    v = _verifier(google, now)
    v.verify(_token())
    now["t"] += 61
    entered, release = threading.Event(), threading.Event()

    def slow():
        entered.set()
        release.wait(10)
        return {"k1": CERT}, 3600.0
    v._source = slow
    result = []

    def stranger():
        try:
            v.verify(_token(kid="made-up"))
        except InvalidIdentity:
            result.append("refused")
    t = threading.Thread(target=stranger)
    t.start()
    try:
        assert entered.wait(10)
        other = threading.Thread(target=lambda: result.append(v.verify(_token()).uid))
        other.start()
        other.join(10)
        assert result == ["uid-123"]                                    # while the fetch is still running
    finally:
        release.set()
        t.join(10)
    assert result == ["uid-123", "refused"]


def test_a_damaged_certificate_is_an_outage_and_not_an_internal_error(now):
    google = Google()
    google.certs = {"k1": "damaged"}
    with pytest.raises(IdentityUnavailable):
        _verifier(google, now).verify(_token())


@pytest.mark.parametrize("answer", ["[]", "{}", '{"k1": 5}', "not json", None])
def test_an_unusable_answer_of_the_certificate_address_is_an_outage(monkeypatch, answer):
    import httpx

    def get(url, timeout):
        if answer is None:
            raise httpx.ConnectError("no connection")
        return httpx.Response(200, text=answer, request=httpx.Request("GET", url))
    monkeypatch.setattr(httpx, "get", get)
    with pytest.raises(IdentityUnavailable):
        identity_module.fetch_google_certs()


# ------------------------------------------------------------------------------------------------ rate limit
def test_the_preview_is_limited_before_the_system_backend_is_asked(env):  # noqa: F811
    limiter = SlidingWindowLimiter(parse("preview=2/60"))
    app.dependency_overrides[r.get_rate_limiter] = lambda: limiter
    from gmp_meal_plan_fixtures import START
    query = {"duration_days": 7, "start_date": START.isoformat(), "time_zone": "Asia/Bahrain"}
    answers = [env["client"].get("/gmp/meal-plans/assessment", params=query, headers=H(A)) for _ in range(3)]
    assert [a.status_code for a in answers] == [200, 200, 429] and env["source"].calls == 2
    assert int(answers[2].headers["Retry-After"]) >= 1


# ---------------------------------------------------------------------------------------------- oversized requests
def _send(chunks, headers=(), path="/gmp/x", limit=100):
    """-> (status, how many chunks the service accepted, whether the route ran to its end)"""
    taken, sent, finished = [], [], []

    async def route(scope, receive, send):
        from fastapi import HTTPException
        from fastapi.responses import JSONResponse
        try:
            while (await receive()).get("more_body"):
                pass
        except HTTPException as exc:
            return await JSONResponse({}, exc.status_code)(scope, receive, send)
        finished.append(1)
        await JSONResponse({})(scope, receive, send)

    async def receive():
        taken.append(1)
        return {"type": "http.request", "body": chunks[len(taken) - 1], "more_body": len(taken) < len(chunks)}

    async def send(message):
        sent.append(message)
    scope = {"type": "http", "path": path, "headers": list(headers), "method": "POST"}
    asyncio.run(BodyLimit(route, max_bytes=limit)(scope, receive, send))
    return sent[0]["status"], len(taken), bool(finished)


def test_an_oversized_body_is_refused_before_it_is_in_memory():
    assert _send([b"x" * 50, b"x" * 50]) == (200, 2, True)                                 # exactly the limit
    assert _send([b"x" * 50] * 1000) == (413, 3, False)                                    # stops at the limit
    assert _send([b"x"], [(b"content-length", b"101")]) == (413, 0, False)                 # declared: never read
    assert _send([b"x" * 50] * 1000, [(b"content-length", b"10")]) == (413, 3, False)      # declared wrongly
    assert _send([b"x" * 500], path="/other")[0] == 200                                    # other routes unchanged


def test_an_oversized_request_is_refused_without_sign_in_and_is_logged(env, caplog):  # noqa: F811
    caplog.set_level("INFO", logger="gmp.requests")
    big = json.dumps({"event": {"x": "y" * 5_000_000}})
    res = env["client"].post("/gmp/internal/glucose-events", content=big, headers={"Content-Type": "application/json"})
    assert res.status_code == 413
    assert "status=413" in caplog.text and "yyyy" not in caplog.text


# ------------------------------------------------------------------------------------------------ malformed input
@pytest.mark.parametrize("path, body", [
    ("/gmp/meal-plans", '{"request_id": 1e99999}'),
    ("/gmp/meal-plans", '{"request_id": "ab\\ud800cdefgh"}'),
    ("/gmp/meal-plans", '{"\\ud800": 1}'),
    ("/gmp/meal-plans/holds/clear", '{"patient_uid": "patientA", "decision_reference": "ab\\ud800"}'),
    ("/gmp/internal/glucose-events", '{"event": 1e99999}')])
def test_values_that_json_cannot_repeat_are_a_422_and_not_an_internal_error(env, path, body):  # noqa: F811
    client = TestClient(app, raise_server_exceptions=False)
    res = client.post(path, content=body, headers={**H(A), "Content-Type": "application/json"})
    assert res.status_code == 422 and res.json()["detail"][0]["loc"][0] == "body"


@pytest.mark.parametrize("start, status", [("9999-12-31", 422), ("9999-12-25", 422), ("9999-06-01", 200)])
def test_a_preview_that_would_end_after_the_last_date_is_a_422(env, start, status):  # noqa: F811
    from test_gmp_calculated_targets import _with_protocol
    box = {**env, "engine": {}}
    _with_protocol(box)                                                 # the end date is needed for calculated targets
    app.dependency_overrides[r.get_engine_config] = lambda: box["engine"]["engine"]
    res = TestClient(app, raise_server_exceptions=False).get(
        "/gmp/meal-plans/assessment", params={"duration_days": 90, "start_date": start, "time_zone": "Asia/Bahrain"},
        headers=H(A))
    assert res.status_code == status


# ------------------------------------------------------------------------------------------- the first requests
def test_the_first_requests_at_the_same_time_open_one_firestore_client(monkeypatch):
    opened, results = [], []

    class Once:
        def __init__(self, path):
            time.sleep(0.05)                                            # long enough for all requests to arrive
            opened.append(path)
            if len(opened) > 1:
                raise ValueError("The default Firebase app already exists")
    monkeypatch.setattr(store_module, "FirestoreStore", Once)
    monkeypatch.setattr(store_module, "get_settings", lambda: types.SimpleNamespace(firebase_credentials="k.json"))
    store_module._open_store.cache_clear()
    try:
        start = threading.Barrier(8)

        def first():
            start.wait(10)
            results.append(store_module.get_store())
        threads = [threading.Thread(target=first) for _ in range(8)]
        [t.start() for t in threads]
        [t.join(10) for t in threads]
        assert len(opened) == 1 and len(results) == 8 and len({id(s) for s in results}) == 1
    finally:
        store_module._open_store.cache_clear()
