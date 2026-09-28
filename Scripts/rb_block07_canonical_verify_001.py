#!/usr/bin/env python3
"""Canonical Block 07 verification runbook.

RB-BLOCK07-CANONICAL-VERIFY-001 — runs the full sealed-pack verification
(B07-01..B07-19) against a ceremony output, with a declared signer authority
and optional sovereign co-signer. `verify_sealed_block07` never grants
canonical authority by itself, so this runbook derives the operational verdict
from the individual checks: canonical only when every check is PASS.

When every check passes and `anchorOnCanonical` + `execute` are set, the pack
is recorded in `ledger.genesis_anchors` — the durable evidence registry. The
insert is a compare-and-bind: it writes only fields the table actually has,
parameterized, in a single transaction.
"""
import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNBOOK_ID = "RB-BLOCK07-CANONICAL-VERIFY-001"
REQUESTED_ACTION = "VERIFY_BLOCK07_CANONICAL"
DISABLE_ENV = "RUNBOOK_DISABLE_BLOCK07_VERIFY"
_HEX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def _authority(value, label: str):
    if value is None:
        return None
    if not isinstance(value, dict):
        fail(f"{label} must be an object")
    for key in ("keyId", "vaultRef"):
        if not isinstance(value.get(key), str) or not value[key].strip():
            fail(f"{label} requires {key}")
    algorithm = value.get("algorithm", "RS256")
    if algorithm not in ("RS256", "ES256"):
        fail(f"{label} algorithm must be RS256 or ES256")
    return value


def _load_evidence(parameters):
    evidence_dir = Path(
        parameters.get("evidenceDir")
        or os.environ.get("KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence")
    )
    digest = parameters.get("evidencePackSha256")
    if digest:
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            fail("evidencePackSha256 must be a 64-char hex digest")
        target = evidence_dir / f"{digest}.json"
        if not target.is_file():
            candidates = list(evidence_dir.glob(f"*{digest[:16]}*.json"))
            if len(candidates) != 1:
                fail(f"no unique evidence file for digest {digest[:16]}…")
            target = candidates[0]
    else:
        name = parameters.get("evidencePackFile")
        if not isinstance(name, str) or not name.endswith(".json"):
            fail("evidencePackFile or evidencePackSha256 is required")
        target = evidence_dir / name
    if not target.is_file():
        fail(f"evidence pack not found: {target}")
    raw = target.read_bytes()
    return target, json.loads(raw.decode("utf-8"))


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    from korenet_infrastructure.genesis.block07_canonical import (
        SignerAuthority,
        verify_sealed_block07,
    )
    from korenet_infrastructure.sovereign._evidence import load_hmac_key_from_env

    signer_spec = _authority(parameters.get("signer"), "signer")
    cosigner_spec = _authority(parameters.get("cosigner"), "cosigner")

    def _build(spec):
        if spec is None:
            return None
        cert_path = spec.get("certificatePath")
        return SignerAuthority(
            key_id=spec["keyId"],
            key_vault_ref=spec["vaultRef"],
            algorithm=spec.get("algorithm", "RS256"),
            certificate_thumbprint=spec.get("thumbprint"),
            certificate_pem=(
                Path(cert_path).read_bytes() if cert_path else None
            ),
        )

    target, envelope = _load_evidence(parameters)
    if not isinstance(envelope, dict):
        fail("evidence pack is not a JSON object")

    known_commitments = None
    registry_name = parameters.get("knownCommitmentsFile")
    if registry_name:
        registry_path = Path(registry_name)
        if not registry_path.is_file():
            fail(f"commitment registry not found: {registry_path}")
        known_commitments = json.loads(registry_path.read_text(encoding="utf-8"))
        if not isinstance(known_commitments, list) or any(
            not isinstance(v, str) for v in known_commitments
        ):
            fail("commitment registry must be a JSON list of strings")

    verification_key = None
    key_env = parameters.get("verificationKeyEnv")
    if key_env:
        verification_key = load_hmac_key_from_env(os.environ, var=key_env)

    expected_previous = parameters.get("expectedPreviousBlock")
    if expected_previous is not None and not _HEX_HASH.fullmatch(expected_previous):
        fail("expectedPreviousBlock must be a 0x-prefixed 32-byte hash")

    result = verify_sealed_block07(
        envelope,
        verification_key=verification_key,
        expected_commitment=parameters.get("expectedCommitment"),
        known_commitments=known_commitments,
        expected_previous_block=expected_previous,
        signer_authority=_build(signer_spec),
        cosigner_authority=_build(cosigner_spec),
    )

    checks_passed = all(check.status.value == "PASS" for check in result.checks)
    output = result.to_dict()
    output["status"] = "PASS" if checks_passed else "FAIL" if result.failed else "UNRESOLVED"
    output["runbookId"] = RUNBOOK_ID
    output["correlationId"] = os.environ.get("KORENET_CORRELATION_ID", "")
    output["evidencePack"] = str(target)
    output["canonicalCandidate"] = checks_passed

    execute = parameters.get("execute") is True
    anchor = parameters.get("anchorOnCanonical") is True
    if checks_passed and anchor and execute:
        output["anchor"] = _write_anchor(parameters, envelope, result, target)
    elif anchor and not execute:
        output["anchor"] = "SKIPPED_DRY_RUN"

    print(json.dumps(output, sort_keys=True, allow_nan=False, default=str))
    raise SystemExit(0 if checks_passed else 1 if result.failed else 2)


def _write_anchor(parameters, envelope, result, target: Path):
    import psycopg2

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("anchorOnCanonical requires KORENET_PG_CONNECTION_STRING")

    payload = envelope.get("evidence") or {}
    burn = payload.get("m1_burn") or {}
    fields = {
        "anchor_id": str(uuid.uuid4()),
        "anchor_type": "block07-genesis",
        "anchor_hash": result.commitment,
        "payload_hash": envelope.get("canonical_sha256"),
        "payload_type": "block07-sovereign-genesis-evidence",
        "payload_json": json.dumps(envelope, sort_keys=True, default=str),
        "previous_anchor_hash": payload.get("previous_block_hash"),
        "genesis_block": int(payload.get("anchor_block") or 0),
        "signature_algorithm": envelope.get("sovereign_signature_algorithm", "RS256"),
        "signature": envelope.get("sovereign_signature_base64")
        or envelope.get("lick_signature_hex"),
        "signer_identity": envelope.get("signer_key_id"),
        "blockchain_network": "korechain",
        "blockchain_block_number": payload.get("anchor_block"),
        "blockchain_tx_hash": burn.get("tx_hash"),
        "signer_public_key_hash": hashlib.sha256(
            json.dumps(
                {
                    "signer": envelope.get("signer_key_id"),
                    "cosigner": envelope.get("cosigner_key_id"),
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    if raw_connection.startswith(("postgres://", "postgresql://")):
        connection = psycopg2.connect(raw_connection)
    else:
        values = {}
        for item in raw_connection.split(";"):
            if "=" in item:
                key, value = item.split("=", 1)
                values[key.strip().lower().replace(" ", "")] = value.strip()
        connection = psycopg2.connect(
            host=values.get("host") or values.get("server"),
            port=values.get("port", "5432"),
            dbname=values.get("database"),
            user=values.get("username") or values.get("userid") or values.get("user"),
            password=values.get("password"),
            sslmode="require",
        )
    with connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'ledger' AND table_name = 'genesis_anchors'"
            )
            available = {row[0] for row in cursor.fetchall()}
            if "genesis_sequence" in available:
                cursor.execute(
                    "SELECT COALESCE(MAX(genesis_sequence), 0) + 1 "
                    "FROM ledger.genesis_anchors"
                )
                fields["genesis_sequence"] = int(cursor.fetchone()[0])
            bound = {k: v for k, v in fields.items() if k in available and v is not None}
            if not bound:
                fail("ledger.genesis_anchors exposes none of the expected columns")
            columns = ", ".join(f'"{c}"' for c in bound)
            placeholders = ", ".join(["%s"] * len(bound))
            cursor.execute(
                f'INSERT INTO ledger.genesis_anchors ({columns}) VALUES ({placeholders})',
                list(bound.values()),
            )
    return {
        "status": "ANCHORED",
        "anchorId": fields["anchor_id"],
        "table": "ledger.genesis_anchors",
        "evidencePack": str(target),
    }


if __name__ == "__main__":
    main()
