from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path

STEPS = (
    (
        "identity",
        "Emirates Islamic legal identity, EIB@korenet.cloud object and MFA evidence",
    ),
    ("usettle", "USettle founding member mandate and UAE founding partner acceptance"),
    ("corridor", "Middle East corridor scope: AED anchor plus GCC/MEA corridor map"),
    ("topology", "Approved tenant, environment, endpoint and trust registry record"),
    ("credentials", "Secret-store references and access review, never secret values"),
    (
        "korid",
        "Tenant KoreID chain (eib / eib-bio / eib-passport / eib-esim) issuance evidence",
    ),
    ("mtls", "CA-issued client certificate, chain, SAN and revocation test evidence"),
    ("jwt", "Issuer, audience, tenant and negative authorization test evidence"),
    ("lick", "Target-service signing profile and replay rejection evidence"),
    (
        "h2h",
        "H2H SFTP/API endpoints, formats, acknowledgement and test-window evidence",
    ),
    ("realkore", "RealKore instant-rail certification and negative-path results"),
    (
        "banking",
        "Nostro accounts, GL mapping and statement feed (camt.053/MT940) evidence",
    ),
    ("sharia", "Sharia compliance attestation and prohibited-flow screening evidence"),
    ("sandbox", "Sandbox acceptance, reconciliation and failure-recovery results"),
    ("production", "Independent production approval and controlled cutover record"),
)


def event(event_type: str, **fields: object) -> dict:
    return {
        "eventType": event_type,
        "correlationId": str(uuid.uuid4()),
        "causationId": "eib-welcome-pack",
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "source": "eib-offline-console",
        "severity": "INFO",
        **fields,
    }


def initial_state() -> dict:
    return {
        "schemaVersion": 1,
        "tenant": "emirates-islamic",
        "bankSlug": "eib",
        "environment": "sandbox",
        "status": "DRAFT_EVIDENCE_ONLY",
        "execute": False,
        "productionAuthorized": False,
        "requestedStack": {
            "rails": [
                "realkore",
                "h2h-sftp",
                "h2h-api",
                "swift-fin",
                "uaefts-rtgs",
                "aani-ipp",
                "usettle-bridge",
            ],
            "currencies": ["AED", "USD", "EUR", "GBP", "SAR", "INR"],
            "fundedBalance": None,
        },
        "usettle": {
            "membership": "FOUNDING_MEMBER",
            "partnerScope": "UAE_FOUNDING_PARTNER",
            "corridor": "MIDDLE_EAST",
            "seatAccepted": False,
        },
        "evidence": {},
    }


def validate_state(state: dict) -> list[str]:
    default = initial_state()
    if not isinstance(state, dict) or set(state) != set(default):
        raise ValueError("State fields do not match the offline evidence schema")
    for field in (
        "schemaVersion",
        "tenant",
        "bankSlug",
        "environment",
        "status",
        "execute",
        "productionAuthorized",
    ):
        if (
            type(state[field]) is not type(default[field])
            or state[field] != default[field]
        ):
            raise ValueError("State authority or identity fields were changed")
    if state["requestedStack"] != default["requestedStack"]:
        raise ValueError(
            "The rail stack is a request only; no booked balances are allowed"
        )
    if state["usettle"] != default["usettle"]:
        raise ValueError("USettle membership fields are fixed by the founding letter")
    evidence = state["evidence"]
    if not isinstance(evidence, dict) or set(evidence) - {item[0] for item in STEPS}:
        raise ValueError("Unknown evidence field")
    for value in evidence.values():
        if not isinstance(value, str) or not re.fullmatch(
            r"EVID-[A-Za-z0-9-]{1,80}", value
        ):
            raise ValueError(
                "Use register IDs such as EVID-H2H-001, never credentials or personal data"
            )
    return [name for name, _ in STEPS if name not in evidence]


def canonical(payload: dict) -> str:
    if set(payload) != {"tenant", "environment", "eventType", "documentSha256"}:
        raise ValueError("Invalid evidence fields")
    if payload["tenant"] != "emirates-islamic" or payload["environment"] != "sandbox":
        raise ValueError(
            "Only Emirates Islamic sandbox document evidence may be signed"
        )
    if payload["eventType"] != "onboarding.evidence" or not re.fullmatch(
        r"[0-9a-f]{64}", payload["documentSha256"]
    ):
        raise ValueError("Invalid evidence payload")
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def lick_signature(payload: dict, key: bytes, timestamp: str, nonce: str) -> str:
    if len(key) != 32 or not re.fullmatch(r"[0-9a-f]{32}", nonce):
        raise ValueError("A 32-byte sandbox key and 16-byte nonce are required")
    if datetime.fromisoformat(timestamp.replace("Z", "+00:00")).tzinfo is None:
        raise ValueError("Timestamp needs a time zone")
    base = f"{timestamp}.{nonce}.{canonical(payload)}"
    return hmac.new(key, base.encode("utf-8"), hashlib.sha256).hexdigest()


def mint_jwt(key_path: Path, subject: str, lifetime_seconds: int = 3600) -> dict:
    """Mint a sandbox RS256 JWT from the pack's bootstrap signing key."""
    import jwt as pyjwt
    from cryptography.hazmat.primitives import serialization

    if subject != "EIB@korenet.cloud":
        raise ValueError("The sandbox profile only mints tokens for EIB@korenet.cloud")
    if not 60 <= lifetime_seconds <= 86400:
        raise ValueError("Lifetime must be between 60 and 86400 seconds")
    private_key = serialization.load_pem_private_key(
        key_path.read_bytes(), password=None
    )
    now = int(datetime.now(timezone.utc).timestamp())
    claims = {
        "iss": "https://auth.korenet.cloud",
        "aud": "korenet-fleet",
        "sub": subject,
        "tenant": "eib",
        "koreSlug": "eib",
        "roles": ["tenant-operator", "onboarding-submitter"],
        "iat": now,
        "nbf": now - 30,
        "exp": now + lifetime_seconds,
        "jti": str(uuid.uuid4()),
        "env": "sandbox",
    }
    token = pyjwt.encode(
        claims,
        private_key,
        algorithm="RS256",
        headers={"kid": "eib-sandbox-2026-11", "typ": "JWT"},
    )
    return {
        "token": token,
        "claims": claims,
        "algorithm": "RS256",
        "authority": "LOCAL_SANDBOX_ONLY",
    }


def verify_archive(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError("Duplicate or corrupt ZIP member")
        records = json.loads(archive.read("manifest.json"))["files"]
        if len(records) != len({record["path"] for record in records}):
            raise ValueError("Duplicate manifest entry")
        if set(names) != {"manifest.json", *(record["path"] for record in records)}:
            raise ValueError("ZIP inventory differs from manifest")
        for record in records:
            name = record["path"]
            if (
                ".." in name.split("/")
                or name.startswith("/")
                or "\\" in name
                or ":" in name
            ):
                raise ValueError("Unsafe archive path")
            data = archive.read(name)
            if (
                hashlib.sha256(data).hexdigest() != record["sha256"]
                or len(data) != record["bytes"]
            ):
                raise ValueError("Content hash or size mismatch")
    return event(
        "bundle.integrity.checked",
        files=len(records),
        integrity="PASS",
        authenticity="NOT_ATTESTED",
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Emirates Islamic offline evidence console; no network or financial execution"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("wizard", "status", "export-request"):
        sub.add_parser(command).add_argument("--state", type=Path, required=True)
    sub.add_parser("lick-sign").add_argument("--document", type=Path, required=True)
    sub.add_parser("inspect-cert").add_argument(
        "--certificate", type=Path, required=True
    )
    jwt_parser = sub.add_parser("mint-jwt")
    jwt_parser.add_argument("--key", type=Path, required=True)
    jwt_parser.add_argument("--lifetime", type=int, default=3600)
    sub.add_parser("verify-bundle").add_argument("--zip", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "verify-bundle":
        result = verify_archive(args.zip)
    elif args.command == "mint-jwt":
        result = event(
            "sandbox.jwt.minted",
            **mint_jwt(args.key, "EIB@korenet.cloud", args.lifetime),
        )
    elif args.command == "lick-sign":
        key_hex = os.environ.pop("EIB_SANDBOX_LICK_KEY_HEX", "")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", key_hex):
            raise ValueError(
                "Inject a sandbox-only 32-byte hex key through the approved secret manager"
            )
        payload = {
            "tenant": "emirates-islamic",
            "environment": "sandbox",
            "eventType": "onboarding.evidence",
            "documentSha256": hashlib.sha256(args.document.read_bytes()).hexdigest(),
        }
        timestamp = (
            datetime.now(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        nonce = uuid.uuid4().hex
        result = event(
            "sandbox.evidence.signed",
            payload=payload,
            algorithm="HMAC-SHA256",
            headers={
                "X-Kore-LICK-Signature": lick_signature(
                    payload, bytes.fromhex(key_hex), timestamp, nonce
                ),
                "X-Kore-LICK-Timestamp": timestamp,
                "X-Kore-LICK-Nonce": nonce,
            },
            authority="LOCAL_SANDBOX_ONLY",
            profile="timestamp.nonce.canonical-json; fixed string-only schema",
        )
    elif args.command == "inspect-cert":
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes

        public_cert = x509.load_pem_x509_certificate(args.certificate.read_bytes())
        result = event(
            "certificate.inspected",
            sha256=public_cert.fingerprint(hashes.SHA256()).hex(),
            subject=public_cert.subject.rfc4514_string(),
            issuer=public_cert.issuer.rfc4514_string(),
            notBefore=public_cert.not_valid_before_utc.isoformat(),
            notAfter=public_cert.not_valid_after_utc.isoformat(),
            trust="NOT_VERIFIED",
            note="Metadata only; validate CA chain, revocation, SAN/EKU and handshake separately",
        )
    else:
        state = (
            json.loads(args.state.read_text(encoding="utf-8"))
            if args.state.exists()
            else initial_state()
        )
        if args.command != "wizard" and not args.state.exists():
            raise ValueError("State does not exist; run wizard first")
        validate_state(state)
        if args.command == "wizard":
            for name, description in STEPS:
                current = state["evidence"].get(name, "")
                value = input(
                    f"{name}: {description}\nEvidence ID [{current or 'unrecorded'}], Enter to retain: "
                ).strip()
                if value:
                    state["evidence"][name] = value
                    validate_state(state)
            args.state.parent.mkdir(parents=True, exist_ok=True)
            args.state.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        missing = validate_state(state)
        result = event(
            "onboarding.evidence.review",
            missing=missing,
            evidenceReferences=state["evidence"],
            readiness=(
                "INCOMPLETE"
                if missing
                else "REFERENCES_RECORDED_AWAITING_INDEPENDENT_REVIEW"
            ),
            execute=False,
            productionAuthorized=False,
            note="No approval, account, vault, credential, funding or ledger change is performed",
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (
        ValueError,
        OSError,
        KeyError,
        TypeError,
        EOFError,
        zipfile.BadZipFile,
    ) as error:
        print(
            json.dumps(
                event(
                    "local.tool.failed",
                    severity="ERROR",
                    errorType=type(error).__name__,
                    message="Verify inputs against the tools manual. No remote action performed.",
                    delivery="LOCAL_STDERR_ONLY; attach this event to support",
                )
            ),
            file=sys.stderr,
        )
        sys.exit(1)
