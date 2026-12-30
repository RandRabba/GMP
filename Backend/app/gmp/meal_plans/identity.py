"""Firebase identity for GMP meal plans: ONE patient identity, the Firebase uid. No second login, no linking table.

The patient app (System Backend's Flutter app) signs in with Firebase and sends its Firebase ID token here.
FirebaseTokenVerifier checks it the way Firebase documents for third-party backends
(https://firebase.google.com/docs/auth/admin/verify-id-tokens#verify_id_tokens_using_a_third-party_jwt_library):
  * header alg RS256 and a kid that is one of Google's current securetoken certificates (fetched over HTTPS,
    cached for the max-age Google sends);
  * signature verified with that certificate's public key;
  * aud == the Firebase project id, iss == https://securetoken.google.com/<project id>;
  * exp in the future, iat and auth_time present and not in the future (5 s leeway), sub (= uid) non-empty.
Key rotation: certificates are cached for Google's max-age and re-fetched when they expire. A token whose kid is not
in the cache triggers at most ONE re-fetch per MIN_REFETCH_SECONDS (a newly rotated key is picked up; a flood of
tokens with made-up kids cannot turn into a flood of requests to Google).
Outage: when Google's certificates cannot be fetched or read, the token was NOT judged. That is IdentityUnavailable
(503, retry later), never InvalidIdentity (401, "sign in again"). One request at a time fetches; after a failure the
next attempt is at least RETRY_SECONDS later. Tokens signed with a certificate that is still cached are not affected.
It does NOT check revocation (that needs the Admin SDK, which this backend keeps out of app modules - the storage
guard tests treat firebase_admin as a database driver); tokens expire after at most one hour. Nothing else is
trusted: the uid always comes from the verified token, never from a request body.

Configuration: DMS_FIREBASE_PROJECT_ID (the patient app's Firebase project). Without it verification is NOT
configured and the routes answer 503 - nothing is accepted unverified. The patient ROLE lives in the System Backend
(users/{uid}.role); it is enforced there when GMP fetches the patient-data bundle.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from typing import Callable, Protocol

import jwt

CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
LEEWAY = 5
MIN_REFETCH_SECONDS = 60.0
RETRY_SECONDS = 5.0              # pause after a failed fetch (engineering value)
logger = logging.getLogger(__name__)


class IdentityNotConfigured(RuntimeError):
    """Firebase verification is not configured in this process."""


class InvalidIdentity(ValueError):
    """The token is missing, malformed, expired, signed by an unknown key or for another project."""


class IdentityUnavailable(RuntimeError):
    """The token could not be judged now (Google's certificates are unavailable): retry later."""


@dataclass(frozen=True)
class VerifiedIdentity:
    uid: str
    token: str           # kept only to forward to the System Backend inside the SAME request (never stored/logged)


class TokenVerifier(Protocol):
    def verify(self, token: str) -> VerifiedIdentity: ...


def fetch_google_certs() -> tuple[dict[str, str], float]:
    """Google's current securetoken certificates {kid: PEM} and how long they may be cached (seconds)."""
    import httpx
    try:
        r = httpx.get(CERTS_URL, timeout=5.0)
        r.raise_for_status()
        certs = r.json()
        if not isinstance(certs, dict) or not certs or not all(isinstance(v, str) for v in certs.values()):
            raise ValueError("not a list of certificates")
    except (httpx.HTTPError, ValueError) as exc:
        raise IdentityUnavailable(f"Google signing certificates are unavailable ({type(exc).__name__})") from None
    m = re.search(r"max-age=(\d+)", r.headers.get("cache-control", ""))
    return certs, float(m.group(1)) if m else 3600.0


class FirebaseTokenVerifier:
    def __init__(self, project_id: str | None = None, *,
                 cert_source: Callable[[], tuple[dict[str, str], float]] = fetch_google_certs,
                 clock: Callable[[], float] = time.time):
        self._project = project_id if project_id is not None else os.environ.get("DMS_FIREBASE_PROJECT_ID", "")
        self._source, self._clock = cert_source, clock
        self._certs: dict[str, str] = {}
        self._expires = 0.0
        self._last_fetch = self._last_failure = float("-inf")
        self._lock = threading.Lock()              # the cache; never held during a fetch
        self._fetch_lock = threading.Lock()        # one fetch at a time

    def _cert(self, kid: str) -> str:
        pem, _ = self._cached(kid)
        if pem is None:
            with self._fetch_lock:
                pem, current = self._cached(kid)                   # another request may have fetched meanwhile
                if pem is None:
                    now = self._clock()
                    if now - self._last_failure < RETRY_SECONDS:
                        raise IdentityUnavailable("Google signing certificates are unavailable")
                    if not current or now - self._last_fetch >= MIN_REFETCH_SECONDS:
                        self._fetch(now)
                        pem, _ = self._cached(kid)
        if pem is None:
            raise InvalidIdentity("the token was signed by an unknown key")
        return pem

    def _cached(self, kid: str) -> tuple[str | None, bool]:
        """-> (the certificate for this kid, are the cached certificates still current)"""
        with self._lock:
            current = self._clock() < self._expires
            return (self._certs.get(kid) if current else None), current

    def _fetch(self, now: float) -> None:
        try:
            certs, max_age = self._source()
        except IdentityUnavailable as exc:
            self._last_failure = self._clock()                     # after the wait: those who waited do not wait again
            logger.warning("GMP: sign-in cannot be checked: %s", exc)
            raise
        with self._lock:
            self._certs, self._expires, self._last_fetch = dict(certs), now + max_age, now

    def verify(self, token: str) -> VerifiedIdentity:
        if not self._project:
            raise IdentityNotConfigured("DMS_FIREBASE_PROJECT_ID is not set: Firebase tokens cannot be verified")
        if not token or len(token) > 4096:
            raise InvalidIdentity("missing or oversized token")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError:
            raise InvalidIdentity("malformed token") from None
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            raise InvalidIdentity("unexpected token header")
        from cryptography.x509 import load_pem_x509_certificate
        pem = self._cert(header["kid"])
        try:
            key = load_pem_x509_certificate(pem.encode()).public_key()
        except ValueError:
            logger.warning("GMP: sign-in cannot be checked: a Google signing certificate is damaged")
            raise IdentityUnavailable("a Google signing certificate cannot be read") from None
        try:
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self._project,
                                issuer=f"https://securetoken.google.com/{self._project}", leeway=LEEWAY,
                                options={"require": ["exp", "iat", "aud", "iss", "sub", "auth_time"]})
        except jwt.PyJWTError:
            raise InvalidIdentity("the Firebase ID token was not accepted") from None
        now = self._clock()
        auth_time = claims.get("auth_time")
        if not isinstance(auth_time, (int, float)) or isinstance(auth_time, bool):
            raise InvalidIdentity("auth_time is not a time")
        if claims["iat"] > now + LEEWAY or auth_time > now + LEEWAY:
            raise InvalidIdentity("token issued in the future")
        uid = claims.get("sub")
        if not isinstance(uid, str) or not uid or len(uid) > 128:
            raise InvalidIdentity("the token has no valid uid")
        return VerifiedIdentity(uid=uid, token=token)
