"""The three SYNTHETIC accounts of the hosted test (Audits_And_Reports/GMP_RENDER_TEST_GUIDE.md): made, and deleted afterwards.

    DMS_FIREBASE_CREDENTIALS=<service-account file, outside every repository>
    python integration/render_test_accounts.py check  --project <id> --confirm-dedicated <the same id again>
    python integration/render_test_accounts.py create --project <id> --confirm-dedicated <the same id again>
    python integration/render_test_accounts.py delete --project <id> --confirm-dedicated <the same id again>

check   only reads: check_test_project.py (the project is empty and unused), after the two refusals below. Before anything is
        deployed or created.
create  two patients and one doctor who is linked to the FIRST patient only. The e-mail addresses are fixed (example.com, so
        they belong to nobody). Each password is typed twice and never shown; no option or variable can hold it. Nothing is
        created when the project has any other account. Repeating it completes an interrupted run and sets new passwords.
delete  exactly these three accounts and their documents. Repeating it is safe.

Refused before any contact: dmsa-d5604 (the live DMS project), gmp-verification-test (the project of the storage tests), a
key of another project, a key inside a Git repository, and a configured emulator. Passwords, ids, keys and tokens are never
printed. Exit status: 0 done, 1 REFUSED, 2 NOT CONFIRMED or not completed."""
from __future__ import annotations

import argparse
import getpass
import os
import sys

import check_test_project as chk

PROTECTED = {*chk.PRODUCTION_PROJECTS, "gmp-verification-test"}
PATIENT, OTHER_PATIENT, DOCTOR = ("gmp-render-patient-1@example.com", "gmp-render-patient-2@example.com",
                                  "gmp-render-doctor@example.com")
ACCOUNTS = {PATIENT: ("patient", "SYNTHETIC patient 1"), OTHER_PATIENT: ("patient", "SYNTHETIC patient 2"),
            DOCTOR: ("doctor", "SYNTHETIC doctor")}
MIN_PASSWORD = 12


def guard(project: str, confirmed: str, env) -> str:
    """-> the key file. Contacts nothing."""
    if {project.strip().lower(), confirmed.strip().lower()} & PROTECTED:
        raise chk.Stop(chk.REFUSED, "this project is protected; the hosted test needs a new project of its own")
    if chk.check_id(project, confirmed, env):
        raise chk.Stop(chk.REFUSED, "a demo- project exists only on an emulator")
    key_file = env.get("DMS_FIREBASE_CREDENTIALS", "").strip()
    chk.check_key(project, key_file)
    return key_file


def hidden(prompt: str) -> str:
    """Typed at the keyboard without being shown. A redirected input is refused: it could come from a file or a log."""
    if not sys.stdin or not sys.stdin.isatty():
        raise chk.Stop(chk.REFUSED, "passwords are only read from the keyboard; run this in a normal PowerShell window")
    return getpass.getpass(prompt)


def ask_passwords(ask) -> dict[str, str]:
    out = {}
    for email in ACCOUNTS:
        first = ask(f"Password for {email} (at least {MIN_PASSWORD} characters): ")
        if len(first) < MIN_PASSWORD:
            raise chk.Stop(chk.REFUSED, f"the password has fewer than {MIN_PASSWORD} characters. Nothing was created")
        if ask("The same password again: ") != first:
            raise chk.Stop(chk.REFUSED, "the two passwords are different. Nothing was created")
        out[email] = first
    return out


def connect(project: str, key_file: str):
    """-> (accounts, database) of the real project."""
    import firebase_admin
    from firebase_admin import auth, credentials
    from google.cloud import firestore
    from google.oauth2 import service_account
    app = firebase_admin.initialize_app(credentials.Certificate(key_file),
                                        {"projectId": project, "httpTimeout": chk.TIMEOUT}, name="gmp-render-accounts")
    return auth.Client(app), firestore.Client(
        project=project, credentials=service_account.Credentials.from_service_account_file(key_file))


def existing(accounts) -> dict[str, str]:
    """-> {e-mail: uid} of every account, at most one more than ours are read."""
    users = accounts.list_users(max_results=len(ACCOUNTS) + 1).users
    return {(u.email or f"without e-mail {n}").lower(): u.uid for n, u in enumerate(users)}


def create(accounts, db, passwords) -> str:
    from google.cloud.firestore import SERVER_TIMESTAMP
    have = existing(accounts)
    if set(have) - set(ACCOUNTS):
        raise chk.Stop(chk.REFUSED, "the project has other sign-in accounts, so somebody uses it. Nothing was created")
    typed, uids = passwords(), {}
    for email, (role, name) in ACCOUNTS.items():
        if email in have:
            uids[email] = have[email]
            accounts.update_user(have[email], password=typed[email])
        else:
            uids[email] = accounts.create_user(email=email, password=typed[email], display_name=name).uid
        db.collection("users").document(uids[email]).set(
            {"role": role, "email": email, "fullName": name, "createdAt": SERVER_TIMESTAMP})
    # the link as DMS stores it (DoctorRepository.link): this doctor follows the first patient, and nobody else
    doctor = db.collection("doctors").document(uids[DOCTOR])
    doctor.set({"lastSeq": 1})
    doctor.collection("patients").document(uids[PATIENT]).set(
        {"patientUid": uids[PATIENT], "patientEmail": PATIENT, "linkedAt": SERVER_TIMESTAMP, "seq": 1})
    return (f"CREATED: 2 patients and 1 doctor, linked to {PATIENT} only.\n"
            + "\n".join(f"  {email}  ({role})" for email, (role, _) in ACCOUNTS.items()))


def delete(accounts, db) -> str:
    ours = {email: uid for email, uid in existing(accounts).items() if email in ACCOUNTS}
    # the documents first: when this stops halfway, the accounts still lead to what is left
    if DOCTOR in ours:
        doctor = db.collection("doctors").document(ours[DOCTOR])
        for link in list(doctor.collection("patients").stream()):
            link.reference.delete()
        doctor.delete()
    for uid in ours.values():
        db.collection("users").document(uid).delete()
        accounts.delete_user(uid)
    left = sorted(c.id for c in db.collections(timeout=chk.TIMEOUT))
    return (f"DELETED: {len(ours)} synthetic account(s) and their documents. "
            + (f"Collections still in the database: {', '.join(left)}." if left else "The database is empty."))


def run(command: str, project: str, confirmed: str, env, *, connect=connect, readers=chk.readers, ask=hidden) -> tuple[int, str]:
    try:
        key_file = guard(project, confirmed, env)
        if command == "check":
            return chk.run(project, confirmed, env, readers)
        try:
            accounts, db = connect(project, key_file)
            return chk.OK, delete(accounts, db) if command == "delete" else \
                create(accounts, db, lambda: ask_passwords(ask))
        except chk.Stop:
            raise
        except Exception as exc:                             # its text may name accounts or ids: only its kind is shown
            raise chk.Stop(chk.NOT_CONFIRMED, f"not completed ({type(exc).__name__}); the same command can be repeated") from None
    except chk.Stop as stop:
        return stop.status, f"{'REFUSED' if stop.status == chk.REFUSED else 'NOT CONFIRMED'}: {stop}."


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "create", "delete"))
    parser.add_argument("--project", required=True, help="the exact id of the new test project")
    parser.add_argument("--confirm-dedicated", required=True, metavar="PROJECT",
                        help="the same id again: you state that the project exists only for this test")
    a = parser.parse_args(argv)
    status, message = run(a.command, a.project, a.confirm_dedicated, os.environ)
    print(message)
    return status


if __name__ == "__main__":
    sys.exit(main())
