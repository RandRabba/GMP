"""GMP monitoring: counters (metrics.py), their protected endpoint, and the monitor command against a REAL running
server over HTTP. SYNTHETIC fixtures only."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

import uvicorn  # noqa: E402

import gmp_meal_plan_fixtures as fx  # noqa: E402
from app.gmp.meal_plans import monitor, orchestrator, plan_store, preflight  # noqa: E402
from app.gmp.meal_plans.metrics import metrics  # noqa: E402
from app.gmp.meal_plans.service_auth import GMP, SYSTEM, encode_assertion  # noqa: E402
from app.main import app  # noqa: E402
from app.store import StoreUnavailable  # noqa: E402
from test_gmp_meal_replacement import A, B, H, env, make_plan  # noqa: E402,F401
from test_gmp_preflight import _prod  # noqa: E402

TOKEN = "synthetic-metrics-token-0123456789abcdef"
PATH = "/gmp/internal/metrics"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.setenv("DMS_GMP_METRICS_TOKEN", TOKEN)
    for name in ("LIMITS", "URL", "TOKEN"):
        monkeypatch.delenv(f"DMS_GMP_ALERT_{name}", raising=False)
    metrics.reset()
    yield
    metrics.reset()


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
    yield f"http://127.0.0.1:{s.servers[0].sockets[0].getsockname()[1]}"
    s.should_exit = True
    t.join(10)


def scrape(env):
    r = env["client"].get(PATH, headers={"Authorization": f"Bearer {TOKEN}"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    return r.text


def value(text, name, **labels):
    want = {k: str(v) for k, v in labels.items()}
    return sum(v for (n, ls), v in monitor.parse(text).items() if n == name and want.items() <= dict(ls).items())


def purge(env):
    return env["client"].post("/gmp/internal/assessments/purge", json={}, headers={
        "X-DMS-Service-Assertion": encode_assertion(issuer=SYSTEM, audience=GMP, subject="gmp-maintenance",
                                                    purpose="gmp.assessment_purge")})


def test_the_counters_need_their_own_token(env, monkeypatch):
    c = env["client"]
    for headers in ({}, {"Authorization": "Bearer wrong"}, H(A), {"Authorization": "Bearer \u00e9".encode("latin-1")}):
        assert c.get(PATH, headers=headers).status_code == 401
    for bad in ("", "short"):                                       # not configured: closed, not open
        monkeypatch.setenv("DMS_GMP_METRICS_TOKEN", bad)
        r = c.get(PATH, headers={"Authorization": f"Bearer {bad}"})
        assert r.status_code == 503 and "gmp_requests_total" not in r.text


def test_requests_plans_and_refusals_are_counted_without_any_patient_data(env):
    plan = make_plan(env)
    env["client"].get(f"/gmp/meal-plans/{plan['plan_id']}", headers=H(A))
    env["engine"]["engine"] = orchestrator.production_engine_config()            # nothing released: a refusal
    refused = env["client"].post("/gmp/meal-plans", headers=H(B), json={
        "request_id": "req-refused-1", "duration_days": 7, "start_date": fx.START.isoformat(),
        "time_zone": "Asia/Bahrain"})
    assert refused.json()["status"] == "refused"
    text = scrape(env)
    assert value(text, "gmp_requests_total", method="POST", route="/gmp/meal-plans", status=201) == 1
    assert value(text, "gmp_requests_total", route="/gmp/meal-plans/{plan_id}", status=200) == 1
    assert value(text, "gmp_plan_requests_total", outcome="generated") == 1
    code = refused.json()["refusal"]["reasons"][0]["code"]
    assert value(text, "gmp_plan_requests_total", outcome="refused", reason=code) == 1
    assert value(text, "gmp_request_seconds_count", route="/gmp/meal-plans") == 2
    assert value(text, "gmp_request_seconds_bucket", route="/gmp/meal-plans", le="+Inf") == 2
    for private in (A, B, plan["plan_id"], "req-", "tok-", TOKEN):
        assert private not in text


def test_an_unhandled_error_is_counted_as_a_server_error(env, monkeypatch):
    from fastapi.testclient import TestClient
    monkeypatch.setattr(orchestrator, "request_plan", lambda *a, **k: 1 / 0)
    r = TestClient(app, raise_server_exceptions=False).post("/gmp/meal-plans", headers=H(A), json={
        "request_id": "req-crash-01", "duration_days": 7, "start_date": fx.START.isoformat(), "time_zone": "Asia/Bahrain"})
    assert r.status_code == 500
    assert value(scrape(env), "gmp_requests_total", route="/gmp/meal-plans", status=500) == 1


def test_a_failed_background_regeneration_becomes_visible(env, monkeypatch):
    """Nobody receives an answer from the background run, so without the counter only a log line would show it."""
    from app.routers import gmp_meal_plans as r
    r._run_in_background(env["store"], A, env["engine"]["engine"], lambda: fx.NOW)                 # nothing is owed
    monkeypatch.setattr(orchestrator, "run_pending_regeneration", lambda *a, **k: 1 / 0)
    before = monitor.parse(scrape(env))
    r._run_in_background(env["store"], A, env["engine"]["engine"], lambda: fx.NOW)
    after = monitor.parse(scrape(env))
    assert [a["alert"] for a in monitor.evaluate(before, after, monitor.limits(None))] == ["regeneration_failures"]


def test_the_monitor_reports_a_real_failure_over_http_and_is_quiet_otherwise(env, server, monkeypatch):
    limit = monitor.limits("unavailable=2")
    alerts, seen = monitor.check(server, TOKEN, None, limit)
    assert alerts == [] and seen is not None
    make_plan(env)
    assert purge(env).status_code == 200
    alerts, seen = monitor.check(server, TOKEN, seen, limit)
    assert alerts == []                                                            # normal use: no alert

    def down(*a, **k):
        raise StoreUnavailable("synthetic outage")
    monkeypatch.setattr(plan_store, "purge_expired_assessments", down)
    assert [purge(env).status_code for _ in range(2)] == [503, 503]
    alerts, seen = monitor.check(server, TOKEN, seen, limit)
    assert {a["alert"]: a["count"] for a in alerts} == {"unavailable": 2, "purge_failures": 2}
    assert monitor.check(server, TOKEN, seen, limit)[0] == []                       # reported once, not for ever

    assert monitor.check(server, "wrong", seen, limit)[0][0]["meaning"] == "/gmp/internal/metrics answered 401"
    alerts, kept = monitor.check("http://127.0.0.1:9", TOKEN, seen, limit, timeout=2)
    assert alerts[0]["alert"] == "unreachable" and kept == seen


def test_the_monitor_command_prints_json_lines_and_sets_the_exit_status(env, server, capsys):
    run = lambda url: monitor.main(["--url", url, "--checks", "2", "--interval", "0"])              # noqa: E731
    assert run(server) == 0 and capsys.readouterr().out == ""
    assert run("http://127.0.0.1:9") == 1
    out = capsys.readouterr().out
    lines = [json.loads(x) for x in out.splitlines()]
    assert [x["alert"] for x in lines] == ["unreachable"] * 2 and TOKEN not in out
    with pytest.raises(SystemExit):                                                 # never the token over plain http
        run("http://gmp.example.test")


def test_a_restart_counts_from_zero_and_limits_are_checked():
    key = ("gmp_requests_total", (("method", "GET"), ("route", "/x"), ("status", "500")))
    limit = monitor.limits(None)
    assert monitor.evaluate({key: 9.0}, {key: 9.0}, limit) == []
    assert monitor.evaluate({key: 9.0}, {key: 2.0}, limit)[0]["count"] == 2
    assert monitor.limits("server_errors=3")["server_errors"] == 3
    for bad in ("unknown=1", "unavailable=0", "unavailable=x"):
        with pytest.raises(ValueError):
            monitor.limits(bad)


@pytest.mark.parametrize("over, fragment", [
    ({"DMS_GMP_METRICS_TOKEN": "short"}, "shorter than 32"),
    ({"DMS_GMP_METRICS_TOKEN": "s" * 40}, "must differ"),            # the service secret of _prod
    ({"DMS_GMP_ALERT_LIMITS": "nope=1"}, "bad entry")])
def test_the_startup_check_covers_the_monitoring_settings(tmp_path, over, fragment):
    rep = preflight.check(_prod(tmp_path, **over))
    assert any(fragment in e for e in rep["errors"])


def test_the_startup_check_warns_when_monitoring_is_not_configured(tmp_path):
    assert any("cannot be monitored" in w for w in preflight.check(_prod(tmp_path))["warnings"])
    rep = preflight.check(_prod(tmp_path, DMS_GMP_METRICS_TOKEN=TOKEN))
    assert rep["ok"] and not any("monitored" in w for w in rep["warnings"])


# ------------------------------------------------------------------------------------------- delivery of the alerts
class Receiver:
    """A local HTTP server in the place of the alert service; ``answer`` is the status it gives."""

    def __init__(self):
        self.answer, self.got, outer = 200, [], self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                outer.got.append((outer.answer, self.path, self.headers.get("Authorization"), json.loads(body)))
                self.send_response(outer.answer)
                if outer.answer == 302:
                    self.send_header("Location", f"{outer.url}/elsewhere")
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_GET = do_POST

            def log_message(self, *args):
                pass
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def accepted(self):
        return [body for status, _, _, body in self.got if status == 200]


@pytest.fixture
def receiver(monkeypatch):
    rec = Receiver()
    monkeypatch.setenv("DMS_GMP_ALERT_URL", f"{rec.url}/alerts")
    monkeypatch.setenv("DMS_GMP_ALERT_TOKEN", "synthetic-alert-token")
    yield rec
    rec.http.shutdown()
    rec.http.server_close()


def run_monitor(url, checks=1):
    return monitor.main(["--url", url, "--checks", str(checks), "--interval", "0"])


def test_every_alert_is_delivered_once_with_its_own_token_and_no_other_secret(env, server, receiver, capsys):
    assert run_monitor(server, 2) == 0 and receiver.got == []                      # nothing to report: nothing is sent
    assert run_monitor("http://127.0.0.1:9", 2) == 1
    printed = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert receiver.accepted() == printed and len({x["id"] for x in printed}) == 2
    assert {(path, auth) for _, path, auth, _ in receiver.got} == {("/alerts", "Bearer synthetic-alert-token")}
    assert TOKEN not in json.dumps(receiver.got)


def test_an_alert_that_cannot_be_delivered_is_reported_kept_and_sent_later(receiver):
    d = monitor.Delivery(f"{receiver.url}/alerts", "synthetic-alert-token", timeout=2)
    for n in range(3):
        d.add({"id": str(n), "alert": "unavailable"})
    receiver.answer = 503
    assert d.send() == "the receiver answered 503" and len(d.waiting) == 3 and len(receiver.got) == 1
    receiver.answer = 200
    assert d.send() is None and d.waiting == []
    assert [x["id"] for x in receiver.accepted()] == ["0", "1", "2"]               # all of them, in order
    gone = monitor.Delivery("http://127.0.0.1:9", timeout=2)
    gone.add({"id": "x"})
    assert gone.send().startswith("the receiver did not answer") and len(gone.waiting) == 1


def test_the_monitor_command_says_when_nobody_was_told(env, server, receiver, capsys):
    receiver.answer = 500
    assert run_monitor("http://127.0.0.1:9") == 1
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert [x["alert"] for x in lines] == ["unreachable", "not_delivered"]
    assert (lines[1]["waiting"], lines[1]["dropped"], lines[1]["meaning"]) == (1, 0, "the receiver answered 500")


def test_a_redirect_is_not_followed_and_does_not_count_as_delivered(receiver):
    receiver.answer = 302
    d = monitor.Delivery(f"{receiver.url}/alerts", "synthetic-alert-token", timeout=2)
    d.add({"id": "1"})
    assert d.send() == "the receiver answered 302" and [path for _, path, _, _ in receiver.got] == ["/alerts"]


def test_a_receiver_that_is_down_for_long_does_not_fill_the_memory(monkeypatch):
    monkeypatch.setattr(monitor, "MAX_WAITING", 3)
    d = monitor.Delivery("http://127.0.0.1:9")
    for n in range(5):
        d.add({"id": n})
    assert [a["id"] for a in d.waiting] == [2, 3, 4] and d.dropped == 2


@pytest.mark.parametrize("address", ["http://alerts.example.test/x", "https://user:pw@alerts.example.test", "ftp://x", "x"])
def test_alerts_are_never_sent_to_an_unsafe_address(tmp_path, monkeypatch, address):
    monkeypatch.setenv("DMS_GMP_ALERT_URL", address)
    with pytest.raises(SystemExit):
        run_monitor("http://127.0.0.1:9")
    assert any("DMS_GMP_ALERT_URL must" in e for e in preflight.check(_prod(tmp_path, DMS_GMP_ALERT_URL=address))["errors"])


def test_the_startup_check_covers_the_alert_delivery(tmp_path):
    good = {"DMS_GMP_METRICS_TOKEN": TOKEN, "DMS_GMP_ALERT_URL": "https://alerts.example.test/gmp",
            "DMS_GMP_ALERT_TOKEN": "a-separate-synthetic-token"}
    rep = preflight.check(_prod(tmp_path, **good))
    assert rep["ok"] and not any("ALERT" in x for x in rep["warnings"] + rep["errors"])
    assert any("only printed" in w for w in preflight.check(_prod(tmp_path, DMS_GMP_METRICS_TOKEN=TOKEN))["warnings"])
    for over in ({"DMS_GMP_ALERT_TOKEN": TOKEN}, {"DMS_GMP_ALERT_URL": "http://127.0.0.1:1/x"}):
        assert not preflight.check(_prod(tmp_path, **{**good, **over}))["ok"], over
