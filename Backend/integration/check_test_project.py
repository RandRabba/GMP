"""READ-ONLY check of a Firebase project BEFORE anything is deployed to it or written there (TESTING.md, section 4a).

    DMS_FIREBASE_CREDENTIALS=<service-account file, outside every repository>
    python integration/check_test_project.py --project <exact project id> --confirm-dedicated <the same id again>

It never deploys and never writes: it lists the names of the top-level collections, and asks Firebase Authentication for
at most one account. Names, accounts, keys and tokens are never printed.

Checked, in this order; the first problem stops the run:
  1. the id is written exactly, twice, and is not the production project of DMS;
  2. no emulator is configured (it would answer instead of the real project and look empty);
  3. the key file is a service account of exactly this project and lies outside every Git repository;
  4. the project has no sign-in accounts: people already using it would mean that it is not a test project;
  5. the "(default)" database exists and has no collection at all.

A program cannot see WHY a project was created. --confirm-dedicated is the statement of the person who runs this that it
exists only for GMP's tests; the checks above can contradict that statement, never replace it.

Exit status: 0 confirmed, 1 REFUSED (wrong or used project), 2 NOT CONFIRMED (something could not be read), 3 rehearsal on
a local emulator with a "demo-" id: it checks this script and is never evidence for a real project.
Only 0 allows a deployment, and only directly afterwards: the answer describes the moment of the check."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

PRODUCTION_PROJECTS = {"dmsa-d5604"}             # Documentation/GMP_REMAINING_BLOCKERS.md: never used for tests
PROJECT_ID = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
TIMEOUT = 30
OK, REFUSED, NOT_CONFIRMED, REHEARSAL = 0, 1, 2, 3


class Stop(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def in_repository(path: Path) -> bool:
    return any((folder / ".git").exists() for folder in path.resolve().parents)


def check_id(project: str, confirmed: str, env) -> bool:
    """-> True for a rehearsal. Reads nothing but its arguments."""
    if project.strip().lower() in PRODUCTION_PROJECTS or confirmed.strip().lower() in PRODUCTION_PROJECTS:
        raise Stop(REFUSED, "this is the production project of DMS")
    if not PROJECT_ID.fullmatch(project):
        raise Stop(REFUSED, "this is not a valid project id; copy it exactly from the Firebase console")
    if confirmed != project:
        raise Stop(REFUSED, "--confirm-dedicated must repeat exactly the same project id")
    other = env.get("GMP_FIRESTORE_REAL_PROJECT", "")
    if other and other != project:
        raise Stop(REFUSED, "GMP_FIRESTORE_REAL_PROJECT names another project")
    emulators = [env[k] for k in ("FIRESTORE_EMULATOR_HOST", "FIREBASE_AUTH_EMULATOR_HOST") if env.get(k)]
    if not project.startswith("demo-"):
        if emulators:
            raise Stop(REFUSED, "an emulator is configured; it would answer instead of the real project")
        return False
    if not env.get("FIRESTORE_EMULATOR_HOST") or \
            any(e.split(":")[0] not in ("127.0.0.1", "localhost") for e in emulators):
        raise Stop(REFUSED, "a demo- project exists only on a local emulator")
    return True


def check_key(project: str, key_file: str) -> None:
    if not key_file:
        raise Stop(NOT_CONFIRMED, "DMS_FIREBASE_CREDENTIALS is not set: the path of the service-account file is missing")
    if in_repository(Path(key_file)):
        raise Stop(REFUSED, "the key file is inside a Git repository; move it elsewhere first")
    try:
        key = json.loads(Path(key_file).read_text(encoding="utf-8"))
        kind, owner, account = key.get("type"), key.get("project_id"), str(key.get("client_email"))
    except (OSError, ValueError, AttributeError):
        raise Stop(NOT_CONFIRMED, "DMS_FIREBASE_CREDENTIALS is not a readable service-account file") from None
    if kind != "service_account":
        raise Stop(NOT_CONFIRMED, "DMS_FIREBASE_CREDENTIALS is not a service-account file")
    if owner != project or not account.endswith(f"@{project}.iam.gserviceaccount.com"):
        raise Stop(REFUSED, "the service-account file belongs to another project")


def check_accounts(first_account) -> None:
    """``first_account()``: whether the project has any sign-in account."""
    try:
        used = first_account()
    except Exception as exc:                                             # the text may name accounts: only the type is shown
        if "CONFIGURATION_NOT_FOUND" in str(exc):                        # Authentication was never set up: no accounts
            return
        raise Stop(NOT_CONFIRMED, f"the sign-in accounts could not be read ({type(exc).__name__})") from None
    if used:
        raise Stop(REFUSED, "the project has sign-in accounts, so somebody uses it")


def check_empty(collections) -> None:
    """``collections()``: the top-level collections, also those that hold only nested documents."""
    try:
        found = len(list(collections()))
    except Exception as exc:
        raise Stop(NOT_CONFIRMED, f"the (default) database could not be read ({type(exc).__name__}); does it exist?") from None
    if found:
        raise Stop(REFUSED, f"the database is not empty: {found} top-level collection(s). Nothing was changed")


def readers(project: str, key_file: str, rehearsal: bool):
    """The only two calls this script makes to the project."""
    from google.cloud import firestore
    if rehearsal:
        from google.auth.credentials import AnonymousCredentials
        db = firestore.Client(project=project, credentials=AnonymousCredentials())
        return (lambda: False), (lambda: db.collections(timeout=TIMEOUT))
    import firebase_admin
    from firebase_admin import auth, credentials
    from google.oauth2 import service_account
    app = firebase_admin.initialize_app(credentials.Certificate(key_file),
                                        {"projectId": project, "httpTimeout": TIMEOUT}, name="gmp-project-check")
    db = firestore.Client(project=project, credentials=service_account.Credentials.from_service_account_file(key_file))
    return (lambda: bool(auth.list_users(max_results=1, app=app).users)), (lambda: db.collections(timeout=TIMEOUT))


def run(project: str, confirmed: str, env, connect=readers) -> tuple[int, str]:
    try:
        rehearsal = check_id(project, confirmed, env)
        key_file = env.get("DMS_FIREBASE_CREDENTIALS", "").strip()
        if not rehearsal:
            check_key(project, key_file)
        try:
            first_account, collections = connect(project, key_file, rehearsal)
        except Exception as exc:
            raise Stop(NOT_CONFIRMED, f"no connection could be prepared ({type(exc).__name__})") from None
        check_accounts(first_account)
        check_empty(collections)
    except Stop as stop:
        return stop.status, f"{'REFUSED' if stop.status == REFUSED else 'NOT CONFIRMED'}: {stop}. Do not deploy."
    if rehearsal:
        return REHEARSAL, "REHEARSAL on a local emulator: empty. This is not evidence for a real project."
    return OK, f"CONFIRMED: {project} has no collections and no sign-in accounts. Nothing was deployed or written."


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", required=True, help="the exact id of the test project")
    parser.add_argument("--confirm-dedicated", required=True, metavar="PROJECT",
                        help="the same id again: you state that the project exists only for GMP's tests")
    args = parser.parse_args(argv)
    status, message = run(args.project, args.confirm_dedicated, os.environ)
    print(message)
    return status


if __name__ == "__main__":
    sys.exit(main())
