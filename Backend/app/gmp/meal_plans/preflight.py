"""Start-up configuration check of the GMP meal-plan service (operations tool; reads the environment only).

    python -m app.gmp.meal_plans.preflight [--development]

Production mode (the default) applies the deployment rules of DEPLOYMENT.md; --development only checks that what is
set is well formed. The report is JSON: {"mode", "ok", "errors": [...], "warnings": [...], "activation": {...}}. Exit
status 1 when there is any error. Secret VALUES are never printed - only the variable names and what is wrong.

The check changes nothing and contacts nothing (no Firestore, no System Backend, no Firebase).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from urllib.parse import urlparse

from . import metrics, monitor, preferences, rate_limit
from .library import LibraryUnavailable
from .release_inputs import PINNED, load_pinned

REQUIRED_FOR_GENERATION = ("catalogue", "template_registry", "policy")
PRODUCTION_PROJECT = "dmsa-d5604"                # the live Firebase project of DMS: real patients
PRODUCTION_APPROVAL_ENV = "DMS_GMP_PRODUCTION_PROJECT_APPROVED"       # must be exactly that project id
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}


def _ml_available() -> bool:
    try:
        return importlib.util.find_spec("dms_ml.meal_plan") is not None
    except (ImportError, ValueError):
        return False


def _service_account_project(path: str) -> str | None:
    """The project a service-account key file belongs to; None when it is not such a file."""
    try:
        with open(path, encoding="utf-8") as f:
            key = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(key, dict) and key.get("type") == "service_account" and all(
        isinstance(key.get(k), str) and key[k].strip() for k in ("project_id", "client_email", "private_key"))
    return key["project_id"].strip() if ok else None


def check(env: dict[str, str] | None = None, production: bool = True) -> dict:
    env = dict(os.environ if env is None else env)
    errors: list[str] = []
    warnings: list[str] = []

    def get(name: str) -> str:
        return (env.get(name) or "").strip()

    # demo mode must never run in production
    if production and get("DMS_GMP_DEMO_MODE"):
        errors.append("DMS_GMP_DEMO_MODE is set: the synthetic demo must not run in production")

    # identity and storage
    if production and not get("DMS_FIREBASE_PROJECT_ID"):
        errors.append("DMS_FIREBASE_PROJECT_ID is not set: Firebase ID tokens cannot be verified")
    creds = get("DMS_FIREBASE_CREDENTIALS")
    if creds and not os.path.isfile(creds):
        errors.append("DMS_FIREBASE_CREDENTIALS names a file that does not exist")
    elif creds and _service_account_project(creds) is None:
        errors.append("DMS_FIREBASE_CREDENTIALS is not a service-account key file: every storage operation would fail")
    elif production and not creds:
        errors.append("DMS_FIREBASE_CREDENTIALS is not set: the service would use local SQLite, not Firestore")
    elif creds and get("DMS_FIREBASE_PROJECT_ID") not in ("", _service_account_project(creds)):
        warnings.append("DMS_FIREBASE_CREDENTIALS belongs to another project than DMS_FIREBASE_PROJECT_ID: sign-in and "
                        "database are then in two projects; check that this is intended")

    # the live project is refused in both modes unless somebody approved it by name: a test deployment with a wrong
    # setting or key must not reach real patients
    used = [name for name, project in (
        ("DMS_FIREBASE_PROJECT_ID", get("DMS_FIREBASE_PROJECT_ID")),
        ("the key file of DMS_FIREBASE_CREDENTIALS", _service_account_project(creds) if creds else None))
        if (project or "").lower() == PRODUCTION_PROJECT]
    if used and env.get(PRODUCTION_APPROVAL_ENV) != PRODUCTION_PROJECT:
        errors.append(f"{' and '.join(used)}: this is the production project {PRODUCTION_PROJECT}. It is refused unless "
                      f"{PRODUCTION_APPROVAL_ENV} approves it (DEPLOYMENT.md, section 2)")

    # Google's client library obeys this variable by itself: patient data would go, unencrypted, to an emulator
    if production and get("FIRESTORE_EMULATOR_HOST"):
        errors.append("FIRESTORE_EMULATOR_HOST is set: the service would store patient data in an emulator, not in "
                      "Firestore")

    # the in-process ML library (the meal-plan engine) must be importable
    if not _ml_available():
        errors.append("the ML meal-plan library (dms_ml.meal_plan) is not importable: install the authoritative ML "
                      "repository as a package or put it on PYTHONPATH")

    # storage: in production Firestore only; a SQLite path next to Firestore credentials is a leftover
    if production and creds and get("DMS_SQLITE_PATH"):
        warnings.append("DMS_SQLITE_PATH is set although Firestore is configured: it is ignored; remove it")

    # System Backend link
    url = get("DMS_SYSTEM_BACKEND_URL")
    if not url:
        (errors if production else warnings).append(
            "DMS_SYSTEM_BACKEND_URL is not set: patient data and doctor links are unavailable (503)")
    else:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.netloc:
            errors.append("DMS_SYSTEM_BACKEND_URL is not an http(s) URL")
        elif production and (u.scheme != "https" or (u.hostname or "") in _LOCAL_HOSTS):
            errors.append("DMS_SYSTEM_BACKEND_URL must be an https URL of a non-local host in production")

    # service-to-service secret
    secret = env.get("DMS_GMP_SERVICE_SECRET") or ""
    if len(secret) < 32:
        (errors if production or secret else warnings).append(
            "DMS_GMP_SERVICE_SECRET is missing or shorter than 32 characters")
    elif secret in {env.get("DMS_JWT_SECRET"), env.get("DMS_GMP_AUTH_KEY")}:
        errors.append("DMS_GMP_SERVICE_SECRET must differ from DMS_JWT_SECRET and DMS_GMP_AUTH_KEY")

    # monitoring
    scrape = env.get(metrics.TOKEN_ENV) or ""
    if not scrape:
        if production:
            warnings.append(f"{metrics.TOKEN_ENV} is not set: the service cannot be monitored (metrics answer 503)")
    elif len(scrape) < metrics.MIN_TOKEN:
        errors.append(f"{metrics.TOKEN_ENV} is shorter than {metrics.MIN_TOKEN} characters")
    elif scrape in {secret, env.get("DMS_JWT_SECRET"), env.get("DMS_GMP_AUTH_KEY")}:
        errors.append(f"{metrics.TOKEN_ENV} must differ from every other secret")
    try:
        monitor.limits(env.get(monitor.LIMITS_ENV))
    except ValueError as exc:
        errors.append(str(exc))

    alert_url, alert_token = get(monitor.ALERT_URL_ENV), env.get(monitor.ALERT_TOKEN_ENV) or ""
    if alert_url and not monitor.safe_address(alert_url):
        errors.append(f"{monitor.ALERT_URL_ENV} must be an https address without a user name")
    elif production and alert_url and urlparse(alert_url).scheme != "https":
        errors.append(f"{monitor.ALERT_URL_ENV} must use https in production")
    if alert_token and alert_token in {scrape, secret, env.get("DMS_JWT_SECRET"), env.get("DMS_GMP_AUTH_KEY")}:
        errors.append(f"{monitor.ALERT_TOKEN_ENV} must differ from every other secret")
    if production and scrape and not alert_url:
        warnings.append(f"{monitor.ALERT_URL_ENV} is not set: alerts are only printed by the monitor command")

    # rate limits
    raw = env.get(rate_limit.ENV)
    try:
        limits = rate_limit.parse(raw)
        if limits is None and production:
            errors.append(f"{rate_limit.ENV}=off: rate limiting must stay on in production")
    except ValueError as exc:
        errors.append(str(exc))

    # food preferences: a misspelt value must not look like "off"
    try:
        preferences.parse(env.get(preferences.ENV))
    except ValueError as exc:
        errors.append(str(exc))

    # Firestore operation timeout
    t = get("DMS_GMP_FIRESTORE_TIMEOUT_SECONDS")
    if t:
        try:
            if not 0 < float(t) <= 120:
                errors.append("DMS_GMP_FIRESTORE_TIMEOUT_SECONDS must be in (0, 120] seconds")
        except ValueError:
            errors.append("DMS_GMP_FIRESTORE_TIMEOUT_SECONDS must be a number of seconds")

    # CORS
    origins = [o.strip() for o in get("DMS_CORS_ORIGINS").split(",") if o.strip()]
    for o in origins:
        p = urlparse(o)
        if o == "*" or "*" in o:
            errors.append("DMS_CORS_ORIGINS must list explicit origins, never '*'")
        elif p.scheme not in ("http", "https") or not p.netloc or p.path not in ("", "/"):
            errors.append(f"DMS_CORS_ORIGINS entry is not an origin (scheme://host[:port]): {o!r}")
        elif production and p.scheme != "https":
            errors.append(f"DMS_CORS_ORIGINS must use https in production: {o!r}")
    if "DMS_CORS_ORIGIN_REGEX" in env:
        rx = env["DMS_CORS_ORIGIN_REGEX"]
        if rx:
            try:
                re.compile(rx)
            except re.error:
                errors.append("DMS_CORS_ORIGIN_REGEX is not a valid regular expression")
            if rx in (".*", "^.*$", ".+"):
                errors.append("DMS_CORS_ORIGIN_REGEX allows every origin")
    elif production:
        warnings.append("DMS_CORS_ORIGIN_REGEX is unset: the development default (localhost origins) stays active; "
                        "set it to an empty value in production")

    # pinned clinical inputs (activation): the same verification as the running service (release_inputs.py), so an
    # input that passes here is used by the engine, and one the engine would not use is an error here
    activation = {}
    for name in PINNED:
        try:
            res = load_pinned(name, env)
        except LibraryUnavailable:
            errors.append(f"{PINNED[name][0]} cannot be verified: the ML meal-plan library cannot be imported")
            activation[name] = "not verified"
            continue
        if res.problem:
            errors.append(res.problem)
        activation[name] = {"not_pinned": "not pinned", "not_registered": "not registered",
                            "ok": "pinned and registered"}.get(res.status, res.status)
    if any(activation[n] == "not pinned" for n in REQUIRED_FOR_GENERATION):
        warnings.append("not every required release input is pinned (catalogue, template registry, policy): every "
                        "generation request will be refused until a release is pinned")
    if activation["target_protocol"] == "not pinned":
        warnings.append("no target protocol is pinned: targets must be entered for each patient")

    if production and not get("DMS_JWT_SECRET"):
        warnings.append("DMS_JWT_SECRET is unset: the legacy routes fall back to a local secret file")

    return {"mode": "production" if production else "development", "ok": not errors, "errors": errors,
            "warnings": warnings, "activation": activation}


def main(argv: list[str]) -> int:
    if argv not in ([], ["--development"]):
        print(__doc__.split("\n\n")[1])
        return 2
    report = check(production=not argv)
    print(json.dumps(report, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
