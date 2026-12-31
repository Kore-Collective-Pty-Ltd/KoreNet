"""Identity and object binding for internal approvals. No signing on behalf of others."""

import hashlib
import json
import os
import time
import uuid
from pathlib import Path

import jwt
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

HUMANS = {"bryan@korenet.cloud", "buddyf@korenet.cloud", "guy@korenet.cloud"}
AGENT = "iron-sheikh"
ROSTER = (
    Path(__file__).resolve().parent.parent.parent
    / "config/escrow/escrow-signers.roster.json"
)


def operator(user):
    """M365 session sub is the Entra object ID. Never accept a posted actor or role."""
    email = user.get("email")
    if email == "bryan@korecollective.co.za":
        email = "bryan@korenet.cloud"
    if email not in HUMANS or user.get("auth_method") != "m365":
        return None
    try:
        tenant = uuid.UUID(os.environ["AZURE_TENANT_ID"])
        oid = uuid.UUID(user["sub"])
        if not oid.int or not tenant.int or uuid.UUID(user["tenant"]) != tenant:
            return None
        entries = json.loads(ROSTER.read_text(encoding="utf-8-sig"))["signers"]
        matches = [
            row
            for row in entries
            if row.get("signerId") == email
            or str(row.get("entraObjectId")).lower() == str(oid)
        ]
        if (
            len(matches) == 1
            and matches[0]["signerId"] == email
            and uuid.UUID(matches[0]["entraObjectId"]) == oid
        ):
            return email
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return None
    return None


def envelope_revision(env):
    return hashlib.sha256(
        json.dumps(env, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def reviewable(env):
    if env.get("status") != "sent" or env.get("trustedQuorumPayloadSha256"):
        return False
    try:
        payload = json.loads(env["payload"])
    except ValueError:
        payload = None
    return not (
        isinstance(payload, dict) and payload.get("kind") == "QUORUM_REQUEST_PROJECTION"
    )



def local_approval_key_status():
    """Local configuration diagnostic, never proof of API trust or authorization.

    Only status strings are returned; no PEM, fingerprint, certificate or
    exception detail. The check is read-only and does not mint a proof.
    """
    def read_key(env_name, loader, expected_type):
        pem = os.getenv(env_name)
        if not pem:
            return "missing", None
        try:
            key = loader(pem.encode("utf-8"))
            if not isinstance(key, expected_type) or key.key_size < 2048:
                return "invalid", None
            return "configured", key
        except (ValueError, TypeError, UnsupportedAlgorithm):
            return "invalid", None

    portal_status, portal_key = read_key(
        "SIGNING_APPROVAL_PRIVATE_KEY",
        lambda pem: serialization.load_pem_private_key(pem, password=None),
        rsa.RSAPrivateKey,
    )
    agent_status, agent_key = read_key(
        "IRON_SHEIKH_APPROVAL_PUBLIC_KEY",
        serialization.load_pem_public_key,
        rsa.RSAPublicKey,
    )
    separation = "unverified"
    if portal_key is not None and agent_key is not None:
        separation = (
            "separate"
            if portal_key.public_key().public_numbers() != agent_key.public_numbers()
            else "same-key"
        )
    return {
        "portalKey": portal_status,
        "agentKey": agent_status,
        "keySeparation": separation,
        "apiTrust": "unverified",
    }


def portal_approval_key_ready():
    """Local capability only; the API must still authenticate and authorize each proof."""
    status = local_approval_key_status()
    return (
        status["portalKey"] == "configured"
        and status["agentKey"] != "invalid"
        and status["keySeparation"] != "same-key"
    )


def portal_proof(user, kind, item_id, revision, reason):
    actor = operator(user)
    if not actor:
        raise ValueError("unauthorized")
    if not portal_approval_key_ready():
        raise ValueError("portal approval key configuration unavailable")
    now = int(time.time())
    return jwt.encode(
        {
            "iss": "signing-portal",
            "aud": "korenet-internal-approval",
            "sub": actor,
            "oid": user["sub"],
            "tid": user["tenant"],
            "iat": now,
            "exp": now + 90,
            "jti": str(uuid.uuid4()),
            "kind": kind,
            "item": item_id,
            "revision": revision,
            "decision": "READ" if kind == "queue" else "APPROVED",
            "reason": reason,
        },
        os.environ["SIGNING_APPROVAL_PRIVATE_KEY"],
        algorithm="RS256",
    )


def agent_approval(token, kind, item_id, *, read=False):
    """The independent Node Desk key authenticates the exact, short-lived verdict."""
    if not isinstance(token, str) or len(token) > 16384:
        raise ValueError("invalid proof")
    key = os.environ["IRON_SHEIKH_APPROVAL_PUBLIC_KEY"]
    claims = jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience="korenet-internal-approval",
        issuer="iron-sheikh",
        options={"require": ["exp", "iat", "sub", "jti"]},
    )
    if (
        claims["sub"] != AGENT
        or claims.get("decision") != ("READ" if read else "APPROVED")
        or claims.get("kind") != kind
        or claims.get("item") != item_id
        or not 0 < claims["exp"] - claims["iat"] <= 300
        or (not read and claims.get("fabricated") is not False)
        or not all(
            isinstance(claims.get(k), str) and 0 < len(claims[k].strip()) <= 500
            for k in (
                ("reason", "revision", "jti")
                if read
                else ("evidence", "reason", "revision", "jti")
            )
        )
    ):
        raise ValueError("invalid adjudication")
    return claims
