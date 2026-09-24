"""Q.U.E.S.T. request envelope for outbound benjii-prime / VectorMesh calls.

Produces the headers benjii-prime's Q.U.E.S.T. validator verifies inbound, in
the order it checks them:
  1. ``Authorization: Bearer <JWT>`` — a short-lived HS256 fleet JWT whose
     ``iss``/``aud`` match the validator, minted from the shared secret
     (Key Vault / Workload Identity injected).
  2. ``x-kore-lick-signature`` / ``-timestamp`` / ``-nonce`` + ``x-kore-agent-id``
     — a per-call LICK HMAC-SHA256 over ``{timestamp}.{nonce}.{sha256(body)}``.
  3. ``x-kore-id`` — a structurally-valid KoreID (NO_KOREID_NO_DATA).

Keys are read from the environment and never logged. Fail-open: if the signing
material is absent the corresponding headers are omitted (the server is the
enforcement point), so the chat still works without unified memory.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid

from .config import Settings


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def mint_fleet_jwt(settings: Settings) -> str:
    """Mint a short-lived HS256 fleet JWT, or fall back to a static bearer token."""
    secret = settings.jwt_secret
    if not secret:
        return settings.fleet_jwt
    now = int(time.time())
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url(
        json.dumps(
            {
                "iss": settings.jwt_issuer,
                "aud": settings.jwt_audience,
                "sub": f"agent:{settings.lick_agent}@korenet.cloud",
                "iat": now,
                "exp": now + settings.jwt_ttl_seconds,
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def _mint_koreid() -> str:
    """Structurally-valid ephemeral KoreID: ``KID-AGT-FLEET-YYYYMMDD-<16 hex>``."""
    date = time.strftime("%Y%m%d", time.gmtime())
    digest = hashlib.sha256(uuid.uuid4().bytes).hexdigest()[:16]
    return f"KID-AGT-FLEET-{date}-{digest}"


def quest_lick_headers(settings: Settings, body: str = "") -> dict[str, str]:
    """LICK signature + KoreID headers bound to the exact request body."""
    key = settings.lick_hmac_key
    if not key:
        return {}
    timestamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    body_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    message = f"{timestamp}.{nonce}.{body_sha}".encode("utf-8")
    signature = hmac.new(key.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return {
        "x-kore-lick-signature": signature,
        "x-kore-lick-timestamp": timestamp,
        "x-kore-lick-nonce": nonce,
        "x-kore-agent-id": settings.lick_agent,
        "x-kore-id": _mint_koreid(),
    }


def fleet_headers(settings: Settings, method: str, path: str, body: str = "") -> dict[str, str]:
    """Combined fleet JWT + LICK/KoreID envelope for a benjii-prime call.

    ``method``/``path`` are retained for call-site compatibility; the LICK
    signature binds the request body only, matching the server's verifier.
    """
    headers: dict[str, str] = {}
    token = mint_fleet_jwt(settings)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers.update(quest_lick_headers(settings, body))
    return headers
