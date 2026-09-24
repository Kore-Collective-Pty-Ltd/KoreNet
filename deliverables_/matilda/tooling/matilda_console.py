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
    ("identity", "Legal identity, M365 object and MFA evidence"),
    ("mandate", "Development-partner mandate and bank data-sharing authority"),
    ("allocation", "EUR 10B request classification and token identifiers / quantities"),
    ("funding", "Independent source-of-funds and custodian confirmation"),
    ("vault_a", "Vault A ownership, account-link proposal and maker/checker record"),
    ("vault_b", "Vault B ownership and EUR common-ledger-link proposal"),
    ("mapping", "Account mapping, opening balances and no-double-count proof"),
    ("topology", "Approved tenant, environment, endpoint and trust registry record"),
    ("credentials", "Secret-store references and access review, never secret values"),
    ("mtls", "CA-issued client certificate, chain, SAN and revocation test evidence"),
    ("jwt", "Issuer, audience, tenant and negative authorization test evidence"),
    ("lick", "Target-service signing profile and replay rejection evidence"),
    ("banks", "31-bank inventory and per-bank mandates / certification records"),
    ("sandbox", "Sandbox acceptance, reconciliation and failure-recovery results"),
    ("production", "Independent production approval and controlled cutover record"),
)


def event(event_type: str, **fields: object) -> dict:
    return {"eventType": event_type, "correlationId": str(uuid.uuid4()),
            "causationId": "matilda-welcome-pack", "timestampUtc": datetime.now(timezone.utc).isoformat(),
            "source": "matilda-offline-console", "severity": "INFO", **fields}


def initial_state() -> dict:
    return {"schemaVersion": 1, "tenant": "matilda", "environment": "sandbox",
            "status": "DRAFT_EVIDENCE_ONLY", "execute": False, "productionAuthorized": False,
            "requestedAllocation": {"vaultA": {"amount": "10000000000", "currency": "EUR", "fundedBalance": None},
                                    "vaultB": {"amount": None, "currency": "EUR", "fundedBalance": None},
                                    "tokens": [{"symbol": "M1", "quantity": "10000", "contract": None},
                                               {"symbol": None, "quantity": "5000", "basis": "UNRESOLVED_EACH_OR_TOTAL"}],
                                    "tokenDestination": None}, "evidence": {}}


def validate_state(state: dict) -> list[str]:
    default = initial_state()
    if not isinstance(state, dict) or set(state) != set(default):
        raise ValueError("State fields do not match the offline evidence schema")
    for field in ("schemaVersion", "tenant", "environment", "status", "execute", "productionAuthorized"):
        if type(state[field]) is not type(default[field]) or state[field] != default[field]:
            raise ValueError("State authority or identity fields were changed")
    if state["requestedAllocation"] != default["requestedAllocation"]:
        raise ValueError("Allocation is a request only; no booked balances are allowed")
    evidence = state["evidence"]
    if not isinstance(evidence, dict) or set(evidence) - {item[0] for item in STEPS}:
        raise ValueError("Unknown evidence field")
    for value in evidence.values():
        if not isinstance(value, str) or not re.fullmatch(r"EVID-[A-Za-z0-9-]{1,80}", value):
            raise ValueError("Use register IDs such as EVID-IDENTITY-001, never credentials or personal data")
    return [name for name, _ in STEPS if name not in evidence]


def canonical(payload: dict) -> str:
    if set(payload) != {"tenant", "environment", "eventType", "documentSha256"}:
        raise ValueError("Invalid evidence fields")
    if payload["tenant"] != "matilda" or payload["environment"] != "sandbox":
        raise ValueError("Only Matilda sandbox document evidence may be signed")
    if payload["eventType"] != "onboarding.evidence" or not re.fullmatch(r"[0-9a-f]{64}", payload["documentSha256"]):
        raise ValueError("Invalid evidence payload")
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def lick_signature(payload: dict, key: bytes, timestamp: str, nonce: str) -> str:
    if len(key) != 32 or not re.fullmatch(r"[0-9a-f]{32}", nonce):
        raise ValueError("A 32-byte sandbox key and 16-byte nonce are required")
    if datetime.fromisoformat(timestamp.replace("Z", "+00:00")).tzinfo is None:
        raise ValueError("Timestamp needs a time zone")
    base = f"{timestamp}.{nonce}.{canonical(payload)}"
    return hmac.new(key, base.encode("utf-8"), hashlib.sha256).hexdigest()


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
            if ".." in name.split("/") or name.startswith("/") or "\\" in name or ":" in name:
                raise ValueError("Unsafe archive path")
            data = archive.read(name)
            if hashlib.sha256(data).hexdigest() != record["sha256"] or len(data) != record["bytes"]:
                raise ValueError("Content hash or size mismatch")
    return event("bundle.integrity.checked", files=len(records), integrity="PASS", authenticity="NOT_ATTESTED")


def main() -> None:
    parser = argparse.ArgumentParser(description="Matilda offline evidence console; no network or financial execution")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("wizard", "status", "export-request"):
        sub.add_parser(command).add_argument("--state", type=Path, required=True)
    sub.add_parser("lick-sign").add_argument("--document", type=Path, required=True)
    sub.add_parser("inspect-cert").add_argument("--certificate", type=Path, required=True)
    sub.add_parser("verify-bundle").add_argument("--zip", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "verify-bundle":
        result = verify_archive(args.zip)
    elif args.command == "lick-sign":
        key_hex = os.environ.pop("MATILDA_SANDBOX_LICK_KEY_HEX", "")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", key_hex):
            raise ValueError("Inject a sandbox-only 32-byte hex key through the approved secret manager")
        payload = {"tenant": "matilda", "environment": "sandbox", "eventType": "onboarding.evidence",
                   "documentSha256": hashlib.sha256(args.document.read_bytes()).hexdigest()}
        timestamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        nonce = uuid.uuid4().hex
        result = event("sandbox.evidence.signed", payload=payload, algorithm="HMAC-SHA256",
                       headers={"X-Kore-LICK-Signature": lick_signature(payload, bytes.fromhex(key_hex), timestamp, nonce),
                                "X-Kore-LICK-Timestamp": timestamp, "X-Kore-LICK-Nonce": nonce},
                       authority="LOCAL_SANDBOX_ONLY", profile="timestamp.nonce.canonical-json; fixed string-only schema")
    elif args.command == "inspect-cert":
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes

        public_cert = x509.load_pem_x509_certificate(args.certificate.read_bytes())
        result = event("certificate.inspected", sha256=public_cert.fingerprint(hashes.SHA256()).hex(),
                       subject=public_cert.subject.rfc4514_string(), issuer=public_cert.issuer.rfc4514_string(),
                       notBefore=public_cert.not_valid_before_utc.isoformat(), notAfter=public_cert.not_valid_after_utc.isoformat(),
                       trust="NOT_VERIFIED", note="Metadata only; validate CA chain, revocation, SAN/EKU and handshake separately")
    else:
        state = json.loads(args.state.read_text(encoding="utf-8")) if args.state.exists() else initial_state()
        if args.command != "wizard" and not args.state.exists():
            raise ValueError("State does not exist; run wizard first")
        validate_state(state)
        if args.command == "wizard":
            for name, description in STEPS:
                current = state["evidence"].get(name, "")
                value = input(f"{name}: {description}\nEvidence ID [{current or 'unrecorded'}], Enter to retain: ").strip()
                if value:
                    state["evidence"][name] = value
                    validate_state(state)
            args.state.parent.mkdir(parents=True, exist_ok=True)
            args.state.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        missing = validate_state(state)
        result = event("onboarding.evidence.review", missing=missing, evidenceReferences=state["evidence"],
                       readiness="INCOMPLETE" if missing else "REFERENCES_RECORDED_AWAITING_INDEPENDENT_REVIEW",
                       execute=False, productionAuthorized=False,
                       note="No approval, account, vault, credential, funding or ledger change is performed")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, EOFError, zipfile.BadZipFile) as error:
        print(json.dumps(event("local.tool.failed", severity="ERROR", errorType=type(error).__name__,
                               message="Verify inputs against the tools manual. No remote action performed.",
                               delivery="LOCAL_STDERR_ONLY; attach this event to support")), file=sys.stderr)
        sys.exit(1)