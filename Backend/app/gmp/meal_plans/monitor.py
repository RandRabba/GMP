"""Watches a running GMP service and reports problems (operations tool; reads two addresses, changes nothing).

    python -m app.gmp.meal_plans.monitor --url https://<gmp-host> [--interval 60] [--checks N]

Every interval it reads /gmp/health and /gmp/internal/metrics (token: DMS_GMP_METRICS_TOKEN) and prints one JSON line
for every alert. It counts what happened since the previous check, so the first check only sets the starting point.
It runs until it is stopped, or for N checks; the exit status is 1 when anything was reported.

Alerts and their limits per interval (DEPLOYMENT.md section 6). The limits are ENGINEERING values, not clinical ones;
the project lead confirms them before production. Change them with DMS_GMP_ALERT_LIMITS, e.g. "unavailable=10".

Delivery: with DMS_GMP_ALERT_URL every alert is also sent there as JSON (POST; "Authorization: Bearer
<DMS_GMP_ALERT_TOKEN>" when that is set). A message carries the alert, its count and an id, never patient data. One that
could not be delivered is kept and sent again at the next checks, so the receiver may see an id twice, never miss it
silently: the failure itself is printed and sets the exit status. Which service receives the messages and tells a
person (chat, e-mail, on-call) is chosen by the project lead.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import uuid
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

from .metrics import TOKEN_ENV

LIMITS_ENV = "DMS_GMP_ALERT_LIMITS"
ALERT_URL_ENV, ALERT_TOKEN_ENV = "DMS_GMP_ALERT_URL", "DMS_GMP_ALERT_TOKEN"
MAX_WAITING = 1000            # undelivered alerts that are kept; beyond that the oldest are dropped, and it is said
FAILED_REGENERATION = {"technical_failure", "crashed", "retryable_failure"}
RULES = {      # name: (limit, what it means, which counter, which labels)
    "server_errors": (1, "unexpected server errors (5xx other than 503)", "gmp_requests_total",
                      lambda x: x["status"].startswith("5") and x["status"] != "503"),
    "unavailable": (5, "answers 503: storage, System Backend or configuration", "gmp_requests_total",
                    lambda x: x["status"] == "503"),
    "rate_limited": (20, "requests refused by the rate limit (429)", "gmp_requests_total",
                     lambda x: x["status"] == "429"),
    "regeneration_failures": (1, "a critical-glucose regeneration failed technically", "gmp_regenerations_total",
                              lambda x: x["result"] in FAILED_REGENERATION),
    "purge_failures": (1, "the clean-up of expired assessments failed", "gmp_assessment_purges_total",
                       lambda x: x["result"] != "ok"),
}
_LINE = re.compile(r'^(\w+)(?:\{(.*)\})? ([0-9.eE+-]+)$')
_LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')


def limits(raw: str | None) -> dict[str, int]:
    out = {name: rule[0] for name, rule in RULES.items()}
    for part in filter(None, (p.strip() for p in (raw or "").split(","))):
        name, _, value = part.partition("=")
        if name.strip() not in RULES or not value.strip().isdigit() or int(value) < 1:
            raise ValueError(f"{LIMITS_ENV}: bad entry {part!r}")
        out[name.strip()] = int(value)
    return out


def parse(text: str) -> dict[tuple, float]:
    out = {}
    for line in text.splitlines():
        if m := _LINE.match(line):
            out[(m[1], tuple(sorted(_LABEL.findall(m[2] or ""))))] = float(m[3])
    return out


def evaluate(before: dict, after: dict, limit: dict[str, int]) -> list[dict]:
    """The alerts for one interval. A counter that went down means a restart: it is counted from zero."""
    alerts = []
    for name, (_, text, metric, match) in RULES.items():
        n = 0.0
        for key, value in after.items():
            if key[0] == metric and match(dict(key[1])):
                old = before.get(key, 0.0)
                n += value - old if value >= old else value
        if n >= limit[name]:
            alerts.append({"alert": name, "count": int(n), "limit": limit[name], "meaning": text})
    return alerts


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):          # the token is never sent to another address
        return None


def _get(url: str, headers: dict, timeout: float) -> str:
    opener = urllib.request.build_opener(_NoRedirect)
    with opener.open(urllib.request.Request(url, headers=headers), timeout=timeout) as res:
        return res.read(5_000_000).decode("utf-8")


def safe_address(url: str) -> bool:
    """https, or http on this computer only: tokens and alerts never cross a network unencrypted."""
    u = urlsplit(url)
    return bool(u.hostname) and u.username is None and (
        u.scheme == "https" or (u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost", "::1")))


class Delivery:
    """Sends alerts to DMS_GMP_ALERT_URL, oldest first, and keeps those that did not arrive."""

    def __init__(self, url: str, token: str | None = None, timeout: float = 10.0):
        self.url, self.timeout, self.waiting, self.dropped = url, timeout, [], 0
        self.headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}

    def add(self, alert: dict) -> None:
        self.waiting.append(alert)
        if len(self.waiting) > MAX_WAITING:
            self.waiting.pop(0)
            self.dropped += 1

    def send(self) -> str | None:
        """-> None when nothing is waiting any more, else why the first waiting alert could not be delivered."""
        opener = urllib.request.build_opener(_NoRedirect)
        while self.waiting:
            req = urllib.request.Request(self.url, json.dumps(self.waiting[0]).encode(), self.headers, method="POST")
            try:
                opener.open(req, timeout=self.timeout).close()
            except urllib.error.HTTPError as exc:
                return f"the receiver answered {exc.code}"
            except OSError as exc:
                return f"the receiver did not answer ({type(exc).__name__})"
            self.waiting.pop(0)
        return None


def check(base: str, token: str, before: dict | None, limit: dict[str, int], timeout: float = 10.0):
    """One check -> (alerts, the counters for the next check)."""
    try:
        health = json.loads(_get(f"{base}/gmp/health", {}, timeout))
        if health.get("status") != "ok":
            raise ValueError("health is not ok")
        after = parse(_get(f"{base}/gmp/internal/metrics", {"Authorization": f"Bearer {token}"}, timeout))
    except urllib.error.HTTPError as exc:
        return [{"alert": "unreachable", "meaning": f"{urlsplit(exc.url).path} answered {exc.code}"}], before
    except (OSError, ValueError) as exc:
        return [{"alert": "unreachable", "meaning": f"the service did not answer ({type(exc).__name__})"}], before
    return ([] if before is None else evaluate(before, after, limit)), after


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Watch a running GMP service", epilog=__doc__.split("\n\n")[2])
    ap.add_argument("--url", required=True)
    ap.add_argument("--interval", type=float, default=60.0)
    ap.add_argument("--checks", type=int, default=0, help="stop after this many checks (0 = run until stopped)")
    a = ap.parse_args(argv)
    token, alert_url = os.environ.get(TOKEN_ENV, ""), os.environ.get(ALERT_URL_ENV, "")
    if not safe_address(a.url):
        ap.error("--url must be https (http only for this computer): the token is sent to it")
    if not token:
        ap.error(f"{TOKEN_ENV} is not set")
    if alert_url and not safe_address(alert_url):
        ap.error(f"{ALERT_URL_ENV} must be https (http only for this computer)")
    delivery = Delivery(alert_url, os.environ.get(ALERT_TOKEN_ENV)) if alert_url else None
    try:
        limit = limits(os.environ.get(LIMITS_ENV))
    except ValueError as exc:
        ap.error(str(exc))
    before, reported, n = None, False, 0
    while True:
        alerts, before = check(a.url.rstrip("/"), token, before, limit)
        for alert in alerts:
            reported = True
            alert = {"id": uuid.uuid4().hex, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **alert}
            print(json.dumps(alert), flush=True)
            if delivery:
                delivery.add(alert)
        if delivery and (problem := delivery.send()):
            reported = True
            print(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                              "alert": "not_delivered", "waiting": len(delivery.waiting),
                              "dropped": delivery.dropped, "meaning": problem}), flush=True)
        n += 1
        if n == a.checks:
            return int(reported)
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
