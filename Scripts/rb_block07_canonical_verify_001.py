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
parameterized, in a single transaction, and refuses (before the INSERT) when
the table has a NOT NULL column with no default that the runbook has no
evidenced value for.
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

# Azure SQL (PostgreSQL is retired). The catalogue is pinned so a connection
# string naming any other database cannot silently redirect the anchor write.
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def connect_sql(raw: str):
    """Open a transactional (autocommit off) Azure SQL connection."""
    from Scripts._sql_env import connect

    return connect(raw, autocommit=False, timeout=30, database=DATABASE)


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
    from contextlib import closing

    from Scripts._sql_env import try_sql_connection_string

    raw_connection = try_sql_connection_string(SQL_ENV_VAR)
    if not raw_connection:
        fail(f"anchorOnCanonical requires {SQL_ENV_VAR}")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw_connection):
        fail("connection string is not an Azure SQL connection string; PostgreSQL is retired")

    payload = envelope.get("evidence") or {}
    burn = payload.get("m1_burn") or {}
    fields = {
        # Row key: a fresh UUID, exactly as the table's other writer binds it
        # (Scripts/rb_eternal_seal_001.py _persist_seal). The column is a
        # uniqueidentifier PK with no evidenced default.
        "id": str(uuid.uuid4()),
        "anchor_id": str(uuid.uuid4()),
        "anchor_type": "block07-genesis",
        "anchor_hash": result.commitment,
        "payload_hash": envelope.get("canonical_sha256"),
        "previous_anchor_hash": payload.get("previous_block_hash"),
        "blockchain_network": "korechain",
        "blockchain_block_number": payload.get("anchor_block"),
        "blockchain_tx_hash": burn.get("tx_hash"),
        # The pack's LICK seal: HMAC-SHA256 that check B07-16 has verified (an
        # anchor is only written when every check, B07-16 included, is PASS).
        # The label is the one the table's other writer records for a LICK
        # HMAC-SHA256 signature (rb_eternal_seal_001.py _persist_seal).
        "signature": envelope.get("lick_signature_hex"),
        "signature_algorithm": "LICK-HMAC-SHA256",
        "signer_public_key_hash": hashlib.sha256(
            json.dumps(
                {
                    "signer": envelope.get("signer_key_id"),
                    "cosigner": envelope.get("cosigner_key_id"),
                },
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest(),
        # datetime2 has no offset: bind the UTC instant as a naive UTC value.
        "created_at": datetime.now(timezone.utc).replace(tzinfo=None),
    }

    # closing() releases the connection; the inner ``with connection`` commits on
    # a clean exit and rolls back on any exception (single transaction).
    with closing(connect_sql(raw_connection)) as connection, connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COLUMN_NAME, IS_NULLABLE, "
                "CASE WHEN COLUMN_DEFAULT IS NULL "
                "AND COLUMNPROPERTY(OBJECT_ID(N'ledger.genesis_anchors'), COLUMN_NAME, 'IsIdentity') = 0 "
                "AND COLUMNPROPERTY(OBJECT_ID(N'ledger.genesis_anchors'), COLUMN_NAME, 'IsComputed') = 0 "
                "THEN 0 ELSE 1 END "
                "FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = 'ledger' AND TABLE_NAME = 'genesis_anchors'"
            )
            catalogue = [tuple(row) for row in cursor.fetchall()]
            available = {row[0] for row in catalogue}
            bound = {k: v for k, v in fields.items() if k in available and v is not None}
            if not bound:
                fail("ledger.genesis_anchors exposes none of the expected columns")
            # NOT NULL columns the database cannot fill itself (no default,
            # not identity/computed) and this runbook has no evidenced value
            # for. Refuse before the INSERT rather than invent one or let the
            # driver surface a raw constraint violation.
            unbound_required = sorted(
                name
                for name, is_nullable, generated in catalogue
                if str(is_nullable).upper() == "NO" and not generated and name not in bound
            )
            if unbound_required:
                fail(
                    "ledger.genesis_anchors requires values this runbook has no "
                    "evidenced source for: " + ", ".join(unbound_required)
                )
            # Column names come only from the fixed ``fields`` keys above.
            columns = ", ".join(f"[{c}]" for c in bound)
            placeholders = ", ".join(["?"] * len(bound))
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
