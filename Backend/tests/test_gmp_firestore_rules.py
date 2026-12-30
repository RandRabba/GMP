"""No client can reach GMP's Firestore collections directly: the ACCESS RULES of a project, on a local emulator.

Opt-in: start an emulator with the rules file to be checked, and name it (TESTING.md, section 4b). It must be on this
computer; its demo project holds one SYNTHETIC document per collection. The rules live in the project that hosts GMP
(today's rules of the DMS project, or the ones for a test project), so this file has none of its own.
"""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request

import pytest

HOST = os.environ.get("GMP_FIRESTORE_RULES_EMULATOR", "").strip()
pytestmark = pytest.mark.skipif(not HOST, reason="set GMP_FIRESTORE_RULES_EMULATOR to a local emulator with rules")
pytest.importorskip("dms_ml.meal_plan", reason="the ML meal-plan library is not on the path")

from app.gmp.meal_plans import backup  # noqa: E402

PROJECT, PATIENT = "demo-gmp-rules", "patientA"
DOCUMENT = {"fields": {"patient_id": {"stringValue": PATIENT}}}
QUERY = {"structuredQuery": {"from": [{"collectionId": "x"}], "where": {"fieldFilter": {
    "field": {"fieldPath": "patient_id"}, "op": "EQUAL", "value": {"stringValue": PATIENT}}}}}


def _signed_in() -> str:
    """A token as the emulator accepts it (unsigned): the patient whose data are asked for."""
    now, part = int(time.time()), lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return part({"alg": "none", "typ": "JWT"}) + "." + part({
        "iss": f"https://securetoken.google.com/{PROJECT}", "aud": PROJECT, "sub": PATIENT, "user_id": PATIENT,
        "iat": now, "auth_time": now, "exp": now + 3600, "firebase": {"sign_in_provider": "password"}}) + "."


def _call(method, path, token=None, body=None) -> int:
    assert HOST.rsplit(":", 1)[0] in ("127.0.0.1", "localhost"), "only an emulator on this computer"
    req = urllib.request.Request(
        f"http://{HOST}/v1/projects/{PROJECT}/databases/(default)/documents{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.status
    except urllib.error.HTTPError as exc:
        return exc.code


def test_the_emulator_enforces_rules_at_all():
    """An emulator that was started without rules allows everything: the test below would then fail for that reason."""
    assert _call("GET", "/gmp_rules_check/x") == 403


@pytest.mark.parametrize("signed_in", [False, True], ids=["nobody", "the-patient"])
@pytest.mark.parametrize("coll", backup.COLLECTIONS)
def test_no_client_reads_or_changes_a_gmp_collection(coll, signed_in):
    assert _call("PATCH", f"/{coll}/d1", "owner", DOCUMENT) == 200                  # the service itself can
    token = _signed_in() if signed_in else None
    query = json.loads(json.dumps(QUERY).replace('"x"', json.dumps(coll)))
    answers = {"get": _call("GET", f"/{coll}/d1", token), "list": _call("GET", f"/{coll}", token),
               "query": _call("POST", ":runQuery", token, query),
               "create": _call("PATCH", f"/{coll}/new", token, DOCUMENT),
               "update": _call("PATCH", f"/{coll}/d1", token, DOCUMENT),
               "delete": _call("DELETE", f"/{coll}/d1", token)}
    assert set(answers.values()) == {403}, answers
