"""Checks a HOSTED, non-production GMP service from outside, over its real address: SYNTHETIC test accounts only.

    python integration/staging_check.py --synthetic-accounts-only [--report <new file.json>] [--idle-seconds 70]

It answers what no local test can: does the real https address work, does GMP accept a real Firebase sign-in, does it
reach its database and the System Backend from there, and does one patient stay invisible to another.

Settings, from the environment only (never printed, never written to the report):
  GMP_STAGING_URL                 https address of GMP, without a path
  GMP_STAGING_FIREBASE_PROJECT    the project id; the production project of DMS is refused
  GMP_STAGING_FIREBASE_API_KEY    the project's web API key
  GMP_STAGING_PATIENT_EMAIL / _PASSWORD, GMP_STAGING_OTHER_PATIENT_..., GMP_STAGING_DOCTOR_...
                                  three test accounts; the doctor is linked to the first patient only
  GMP_STAGING_METRICS_TOKEN       the service's DMS_GMP_METRICS_TOKEN
  GMP_STAGING_WEB_ORIGIN          the patient web app's origin, when there is one

Every check is PASS, FAIL or NOT RUN (a setting is missing, or an earlier check failed). NOT RUN is never a pass.
Exit status: 0 everything passed, 1 a check failed, 2 refused before the first request, 3 nothing failed but the run is
incomplete. It changes only what a patient's own request changes: with released inputs, the first test patient gets one
new 7-day plan. It never sends a glucose event and never clears a hold.

A run against this computer (http://127.0.0.1) is a REHEARSAL of this script and is reported as such, never as evidence
for a hosted service."""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.gmp.meal_plans.monitor import safe_address  # noqa: E402

PRODUCTION_PROJECTS = {"dmsa-d5604"}             # Documentation/GMP_REMAINING_BLOCKERS.md: never used for tests
SIGN_IN = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"
ACCOUNTS = ("PATIENT", "OTHER_PATIENT", "DOCTOR")
TIME_ZONE, TIMEOUT, APP_WAITS_SECONDS = "Asia/Bahrain", 90.0, 60      # the patient app gives up after 60 seconds
NOT_RELEASED = "policy_not_approved"


class Failed(Exception):
    """The service did not do what the check requires."""


class NotRun(Exception):
    """The check could not be made."""


def need(condition, message: str) -> None:
    if not condition:
        raise Failed(message)


def is_local(url: str) -> bool:
    return urlsplit(url).hostname in ("127.0.0.1", "localhost", "::1")


def problem(env, confirmed: bool, sign_in: str) -> str | None:
    """Why nothing may be sent; None when the run may start."""
    url, project = env.get("GMP_STAGING_URL", ""), env.get("GMP_STAGING_FIREBASE_PROJECT", "")
    if not confirmed:
        return "confirm with --synthetic-accounts-only that no real patient's account is used"
    if not url or not project:
        return "GMP_STAGING_URL and GMP_STAGING_FIREBASE_PROJECT are required"
    if project.lower() in PRODUCTION_PROJECTS:
        return "this is the production project"
    if not safe_address(url) or urlsplit(url).path not in ("", "/") or urlsplit(url).query:
        return "GMP_STAGING_URL must be an https address without a path or a user name"
    if sign_in != SIGN_IN and not (is_local(sign_in) and is_local(url)):
        return "another sign-in address is only possible in a rehearsal on this computer"
    return None


class Run:
    def __init__(self, env, sign_in: str = SIGN_IN, idle_seconds: int = 0):
        self.url, self.env = env["GMP_STAGING_URL"].rstrip("/"), env
        self.sign_in_url, self.idle = sign_in, idle_seconds
        # redirects are never followed: a token must not reach another address
        self.http = httpx.Client(base_url=self.url, timeout=TIMEOUT, follow_redirects=False)
        self.sessions: dict[str, tuple[str, str]] = {}           # account -> (uid, ID token), in memory only
        self.ready, self.plan, self.results, self.slowest = None, None, [], (0.0, "")

    # ------------------------------------------------------------------------------------------------- helpers
    def call(self, method: str, path: str, who: str | None = None, token: str | None = None, **kw) -> httpx.Response:
        if who is not None:
            if who not in self.sessions:
                raise NotRun(f"the {who.lower().replace('_', ' ')} is not signed in")
            token = self.sessions[who][1]
        headers = {**kw.pop("headers", {}), **({"Authorization": f"Bearer {token}"} if token else {})}
        t0 = time.perf_counter()
        r = self.http.request(method, path, headers=headers, **kw)
        self.slowest = max(self.slowest, (round(time.perf_counter() - t0, 2), f"{method} {path.split('?')[0][:60]}"))
        need("Traceback" not in r.text[:20000], "the answer contains a program error")
        return r

    def status(self, expected: int, method: str, path: str, who: str | None = None, **kw) -> httpx.Response:
        r = self.call(method, path, who, **kw)
        need(r.status_code == expected, f"{method} {path.split('/')[2]}...: expected {expected}, got {r.status_code}")
        return r

    def setting(self, name: str) -> str:
        if not self.env.get(name):
            raise NotRun(f"{name} is not set")
        return self.env[name]

    @staticmethod
    def start_date() -> str:
        return (datetime.now(timezone(timedelta(hours=3))).date() + timedelta(days=1)).isoformat()

    # -------------------------------------------------------------------------------------------------- checks
    def health(self):
        """R33 The service answers at its address and says whether released inputs are configured"""
        h = self.status(200, "GET", "/gmp/health").json()
        need(h.get("status") == "ok" and h.get("data_use") == "production", "not a healthy production configuration")
        self.ready = h.get("production_inputs_ready") is True
        return f"released inputs configured: {self.ready}"

    def https_only(self):
        """R33 The same address does not serve GMP without encryption"""
        if is_local(self.url):
            raise NotRun("a rehearsal on this computer uses http")
        try:
            r = httpx.get(self.url.replace("https://", "http://", 1) + "/gmp/health", timeout=20, follow_redirects=False)
        except httpx.HTTPError:
            return "nothing answers on http"
        need(r.status_code in (301, 302, 307, 308) and r.headers.get("location", "").startswith("https://"),
             f"http answers with {r.status_code} instead of a redirect to https")
        return "http only redirects to https"

    def no_sign_in(self):
        """R29 Without a valid sign-in every patient and doctor address answers 401"""
        for method, path in (("GET", "/gmp/meal-plans/active"), ("GET", "/gmp/meal-plans/status"),
                             ("GET", "/gmp/meal-plans/history"), ("GET", "/gmp/clinician/patients/x/hold")):
            for token in (None, "not-a-token", self._forged()):
                r = self.call(method, path, token=token)
                need(r.status_code == 401, f"expected 401 without a valid token, got {r.status_code}"
                     + (" (does the service reach Google's certificates?)" if r.status_code == 503 else ""))
        return "missing, damaged and forged tokens refused"

    def _forged(self) -> str:
        """A token with the right claims, a made-up key id and no real signature."""
        now, project = int(time.time()), self.env["GMP_STAGING_FIREBASE_PROJECT"]
        part = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode()                            # noqa: E731
        return ".".join((part(json.dumps({"alg": "RS256", "kid": "staging-check", "typ": "JWT"}).encode()),
                         part(json.dumps({"aud": project, "iss": f"https://securetoken.google.com/{project}",
                                          "sub": "staging-check", "iat": now - 5, "auth_time": now - 5,
                                          "exp": now + 600}).encode()), part(b"0" * 256)))

    def service_addresses(self):
        """R29 The addresses for the System Backend and the scheduler refuse callers without a service assertion"""
        event = {"event_id": "staging-check", "patient_id": "staging-check", "reading_id": "staging-check",
                 "measured_at": datetime.now(timezone.utc).isoformat(), "classification": "normal",
                 "classification_source": "staging check"}
        for path, body in (("/gmp/internal/glucose-events", {"event": event}),
                           ("/gmp/internal/assessments/purge", {"limit": 1}),
                           ("/gmp/internal/regenerations/run", {"patient_uid": "staging-check"})):
            self.status(401, "POST", path, json=body)
        return "3 addresses, 401 each"

    def oversized(self):
        """R29 A request of 6 MB is refused, and the service keeps answering"""
        try:
            r = self.http.post("/gmp/meal-plans", content=b"x" * 6_000_000, headers={"Content-Type": "application/json"})
            need(r.status_code == 413, f"expected 413, got {r.status_code}")
            how = "413"
        except (httpx.WriteError, httpx.ReadError, httpx.RemoteProtocolError):
            how = "connection closed"
        self.status(200, "GET", "/gmp/health")
        return how

    def cors(self):
        """R29 Browsers may use GMP only from the patient web app's own address"""
        ask = lambda origin: self.call("OPTIONS", "/gmp/meal-plans/status", headers={                 # noqa: E731
            "Origin": origin, "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization"}).headers.get("access-control-allow-origin")
        for origin in ("https://example.org", "http://localhost:5000"):
            need(ask(origin) is None, f"{origin} is allowed (DMS_CORS_ORIGINS, DMS_CORS_ORIGIN_REGEX)")
        if not self.env.get("GMP_STAGING_WEB_ORIGIN"):
            return "other addresses refused; no web app address was given"
        need(ask(self.env["GMP_STAGING_WEB_ORIGIN"]) == self.env["GMP_STAGING_WEB_ORIGIN"], "the web app is not allowed")
        return "only the web app is allowed"

    def _sign_in(self, who: str):
        email, password = (self.setting(f"GMP_STAGING_{who}_{x}") for x in ("EMAIL", "PASSWORD"))
        key = self.setting("GMP_STAGING_FIREBASE_API_KEY")
        r = httpx.post(self.sign_in_url, headers={"X-Goog-Api-Key": key}, timeout=30, follow_redirects=False,
                       json={"email": email, "password": password, "returnSecureToken": True})
        need(r.status_code == 200, f"Firebase refused the sign-in ({r.status_code})")
        uid, token = r.json()["localId"], r.json()["idToken"]
        claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "=="))
        need(claims.get("aud") == self.env["GMP_STAGING_FIREBASE_PROJECT"] and claims.get("sub") == uid,
             "the token is for another project or account")
        need(uid not in {u for u, _ in self.sessions.values()}, "the same account is used twice")
        self.status(200, "GET", "/gmp/meal-plans/status", token=token)
        self.sessions[who] = (uid, token)
        return "signed in; GMP accepted the token and read its database"

    def patient_sign_in(self):
        """R29, R38 GMP accepts the first patient's real Firebase sign-in and can read its database"""
        return self._sign_in("PATIENT")

    def other_sign_in(self):
        """R29, R38 The same for a second patient"""
        return self._sign_in("OTHER_PATIENT")

    def doctor_sign_in(self):
        """R29, R38 The same for a doctor"""
        return self._sign_in("DOCTOR")

    def altered_token(self):
        """R29 A real token with one changed claim is refused"""
        if "PATIENT" not in self.sessions:
            raise NotRun("the patient is not signed in")
        head, body, signature = self.sessions["PATIENT"][1].split(".")
        claims = json.loads(base64.urlsafe_b64decode(body + "=="))
        changed = base64.urlsafe_b64encode(json.dumps({**claims, "sub": "someone-else"}).encode()).rstrip(b"=").decode()
        self.status(401, "GET", "/gmp/meal-plans/status", token=f"{head}.{changed}.{signature}")
        return "401"

    def patient_data(self):
        """R38 GMP gets the patient's own information from the System Backend"""
        r = self.status(200, "GET", f"/gmp/meal-plans/assessment?duration_days=7&start_date={self.start_date()}"
                                    f"&time_zone={TIME_ZONE}", "PATIENT")
        need(r.json().get("status") == "assessed", f"answer: {r.json().get('status')}")
        return "assessed"

    def generation(self):
        """R38 A plan request is refused clearly while nothing is released; otherwise a checked plan is stored"""
        if self.ready is None:
            raise NotRun("the health check failed")
        body = {"request_id": f"staging-{uuid.uuid4().hex[:20]}", "duration_days": 7, "start_date": self.start_date(),
                "time_zone": TIME_ZONE}
        t0 = time.perf_counter()
        r = self.call("POST", "/gmp/meal-plans", "PATIENT", json=body)
        need(time.perf_counter() - t0 < APP_WAITS_SECONDS, "slower than the patient app waits")
        answer = r.json()
        if not self.ready:
            codes = {x.get("code") for x in (answer.get("refusal") or {}).get("reasons", [])}
            need(r.status_code == 200 and answer.get("status") == "refused" and NOT_RELEASED in codes,
                 f"expected the refusal for missing released inputs, got {r.status_code} {sorted(map(str, codes))}")
            self.status(404, "GET", "/gmp/meal-plans/active", "PATIENT")
            return "refused: nothing is released, and no plan exists"
        need(r.status_code == 201 and answer["plan"]["validation"]["passed"] and len(answer["plan"]["days"]) == 7,
             f"no plan: {r.status_code} {answer.get('status')}")
        self.plan = answer["plan"]["plan_id"]
        again = self.status(200, "POST", "/gmp/meal-plans", "PATIENT", json=body).json()
        need(again["plan"]["plan_id"] == self.plan, "repeating the same request made another plan")
        active = self.status(200, "GET", "/gmp/meal-plans/active", "PATIENT").json()
        need(active["plan"] == answer["plan"], "the stored plan differs from the one that was returned")
        return "plan stored, read back unchanged, and not made twice"

    def isolation(self):
        """R29, R38 A patient cannot see another patient's plan or hold"""
        first = self.sessions.get("PATIENT", ("",))[0]
        if not first:
            raise NotRun("the patient is not signed in")
        self.status(403, "GET", f"/gmp/clinician/patients/{first}/hold", "OTHER_PATIENT")
        if self.plan is None:
            raise NotRun("the hold is protected; there is no plan to try, because nothing is released")
        self.status(404, "GET", f"/gmp/meal-plans/{self.plan}", "OTHER_PATIENT")
        return "403 for the hold, 404 for the plan"

    def doctor(self):
        """R29, R38 The linked doctor sees the hold page of the own patient only"""
        for who in ("PATIENT", "OTHER_PATIENT", "DOCTOR"):
            if who not in self.sessions:
                raise NotRun("all three accounts are needed")
        r = self.status(200, "GET", f"/gmp/clinician/patients/{self.sessions['PATIENT'][0]}/hold", "DOCTOR").json()
        need({"active_hold", "holds"} <= set(r), "unexpected answer")
        self.status(403, "GET", f"/gmp/clinician/patients/{self.sessions['OTHER_PATIENT'][0]}/hold", "DOCTOR")
        return "own patient 200, other patient 403"

    def metrics(self):
        """R34 Monitoring works with its token only and contains no account"""
        self.status(401, "GET", "/gmp/internal/metrics", token="wrong-token")
        text = self.status(200, "GET", "/gmp/internal/metrics", token=self.setting("GMP_STAGING_METRICS_TOKEN")).text
        need("gmp_requests_total" in text, "no counters")
        need(not any(uid in text for uid, _ in self.sessions.values()), "the counters contain an account id")
        return "counters without ids"

    def idle_connection(self):
        """R33 A request on a connection that was idle still works (load balancer and server limits)"""
        if not self.idle:
            raise NotRun("use --idle-seconds")
        with httpx.Client(base_url=self.url, timeout=TIMEOUT) as c:
            need(c.get("/gmp/health").status_code == 200, "no answer before the pause")
            time.sleep(self.idle)
            need(c.get("/gmp/health").status_code == 200, "no answer after the pause")
        return f"{self.idle} s"

    CHECKS = (health, https_only, no_sign_in, service_addresses, oversized, cors, patient_sign_in, other_sign_in,
              doctor_sign_in, altered_token, patient_data, generation, isolation, doctor, metrics, idle_connection)

    def all(self) -> dict:
        for check in self.CHECKS:
            try:
                result, detail = "PASS", check(self)
            except NotRun as exc:
                result, detail = "NOT RUN", str(exc)
            except Failed as exc:
                result, detail = "FAIL", str(exc)
            except httpx.HTTPError as exc:                       # its text can contain an address: only its kind is shown
                result, detail = "FAIL", f"no usable answer ({type(exc).__name__})"
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
                result, detail = "FAIL", f"the answer has an unexpected form ({type(exc).__name__})"
            self.results.append({"check": check.__name__, "requirement": check.__doc__, "result": result,
                                 "detail": detail})
        self.http.close()
        count = {k: sum(r["result"] == k for r in self.results) for k in ("PASS", "FAIL", "NOT RUN")}
        return {"kind": "REHEARSAL on this computer: no evidence for a hosted service" if is_local(self.url)
                else "hosted service", "host": urlsplit(self.url).hostname,
                "firebase_project": self.env["GMP_STAGING_FIREBASE_PROJECT"],
                "sign_in": "Firebase" if self.sign_in_url == SIGN_IN else "stand-in, not Firebase",
                "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "count": count,
                "slowest_seconds": self.slowest[0], "slowest": self.slowest[1], "results": self.results}


def main(argv: list[str], env=None) -> int:
    p = argparse.ArgumentParser(prog="staging_check.py")
    p.add_argument("--synthetic-accounts-only", action="store_true")
    p.add_argument("--report", type=Path)
    p.add_argument("--idle-seconds", type=int, default=0)
    p.add_argument("--sign-in-address", default=SIGN_IN, help="rehearsal on this computer only")
    a = p.parse_args(argv)
    env = {k: v.strip() for k, v in (os.environ if env is None else env).items() if k.startswith("GMP_STAGING_")}
    why = problem(env, a.synthetic_accounts_only, a.sign_in_address)
    if why is None and a.report and a.report.exists():
        why = "the report file exists already"
    if why:
        print(f"REFUSED: {why}")
        return 2
    report = Run(env, a.sign_in_address, a.idle_seconds).all()
    for r in report["results"]:
        print(f"{r['result']:8} {r['requirement']}\n         {r['detail']}")
    print(f"\n{report['kind']}: {report['count']}")
    if a.report:
        a.report.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 1 if report["count"]["FAIL"] else 3 if report["count"]["NOT RUN"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
