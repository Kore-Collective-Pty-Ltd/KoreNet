# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-ETERNAL-SEAL-001 -- Durable Eternal Seal for the SQL-authoritative architecture.

Phase 27 / Tier 20 of the OmegaFinal register (ETERNAL_SEAL_VERIFIED). The
in-process seal computed by OmegaCelestialSovereignQuantumOrchestrator is a
static boolean — it does not survive a pod restart. Per amendment A35 the
seal must be *recomputed against the SQL-authoritative deployment* and a
PostgreSQL-era seal must never be reused. This runbook therefore:

    1. binds the seal material to the live MSSQL state — the Block 07
       genesis anchor, a schema fingerprint of KoreNetProd, the monetary
       layers definition digest, and an approver-declared
       ``finalArchitectureDigest`` (bound into the RS256 approval envelope
       via paramsSha256);
    2. derives the OmegaFinal seal surface (omegaHash / celestialSeal /
       quantumSignature) in the same formats the orchestrator emits;
    3. persists the seal as an ``eternal-seal`` row in
       ``ledger.genesis_anchors`` chained to the block07 anchor via
       ``previous_anchor_hash`` — append-only, never overwriting;
    4. performs an independent VERIFY leg that re-reads the row and
       recomputes every digest before emitting ``ETERNAL_SEAL_VERIFIED``;
    5. writes the evidence pack to ``KORENET_EVIDENCE_DIR``.

No money moves, no service state mutates — the only side effect is one
append-only anchor row plus the evidence file.

Fail-closed: missing prerequisite (block07 anchor, attestation digest,
architecture digest, MSSQL connectivity, intent mismatch, disabled flag)
aborts before any write. ``execute=true`` (default false) performs the
durable write; otherwise the script computes and reports only.

Params (KORENET_RUNBOOK_PARAMETERS):
    executionIntentObject   {runbookId, requestedAction=APPLY_ETERNAL_SEAL,
                             verificationOnly=false}
    finalArchitectureDigest hex sha256 of the final deployment architecture
                            inventory (required)
    sovereignAttestationDigest hex sha256 of the stage-9 sovereign
                            attestation evidence (required)
    execute                 bool (default false)
    sealId                  optional explicit seal id (default generated)

Env:
    KORENET_SQL_CONNECTION_STRING   Azure SQL conn string (required)
    KORENET_RUNBOOK_ID              executor-injected
    KORENET_CORRELATION_ID          executor-injected
    KORENET_CONFIRMATION_PHRASE     executor-injected, invariant-checked
    KORENET_EVIDENCE_DIR            evidence output dir
    RUNBOOK_DISABLE_ETERNAL_SEAL    "true" disables
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import korenet_cluster_keys as keys  # noqa: E402
import korenet_mssql  # noqa: E402

RUNBOOK_ID = "RB-ETERNAL-SEAL-001"
REQUESTED_ACTION = "APPLY_ETERNAL_SEAL"
DISABLE_ENV = "RUNBOOK_DISABLE_ETERNAL_SEAL"
ANCHOR_TYPE = "eternal-seal"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))

# Surface constants mirrored from
# Common.Fabric/Services/OmegaCelestialSovereignQuantumOrchestrator.cs so the
# durable seal carries the same semantic frame the in-memory Tier-20
# ceremony emits.
SYSTEM_ID = "KORENET-OMEGA-CELESTIAL-SOVEREIGN-QUANTUM"
OMEGA_STATE = "OMEGA_CELESTIAL_SOVEREIGN_QUANTUM_ETERNAL"
VERSION = "7.7.7"
MASTER_PROMPT_REV = "7.7.7"
SIGNATORIES = ["Bryan Wayne Maiden", "Governor", "Kore Society", "General Benjii"]
TIER20_SERVICES = [
    "korenet-api",
    "korenet-payments",
    "korenet-treasury",
    "korenet-korevault-master",
    "korenet-koreid",
    "koreaudit",
    "korechain-api",
]

REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parent.parent))
MONETARY_LAYERS_FILE = "config/blockchain/genesis-monetary-layers.v1.json"

_HEX64 = frozenset("0123456789abcdef")


def fail(msg: str, extra: dict | None = None) -> None:
    out = {"status": "FAILED", "runbookId": RUNBOOK_ID, "reason": msg}
    if extra:
        out.update(extra)
    print(json.dumps(out))
    sys.exit(1)


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _require_hex64(value, name: str) -> str:
    if not isinstance(value, str):
        fail(f"{name} is required and must be a hex sha256 string")
    v = value.strip().lower()
    if len(v) != 64 or any(c not in _HEX64 for c in v):
        fail(f"{name} must be a 64-char hex sha256, got {value!r}")
    return v


def _canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def _schema_fingerprint(cur) -> str:
    """Deterministic fingerprint of the MSSQL schema — proves the seal binds
    the SQL-authoritative database, not a PostgreSQL-era deployment."""
    cur.execute(
        "SELECT table_schema, table_name, column_name, data_type, ordinal_position "
        "FROM information_schema.columns ORDER BY table_schema, table_name, ordinal_position"
    )
    rows = cur.fetchall()
    canonical = "\n".join("|".join(str(p) for p in r) for r in rows)
    return _sha256_hex(canonical.encode("utf-8"))


def _load_block07_anchor(cur) -> dict:
    cur.execute(
        "SELECT TOP 1 anchor_id, anchor_hash, genesis_block, genesis_sequence, "
        "signature, signer_identity, blockchain_network, blockchain_tx_hash, "
        "blockchain_block_number, created_at "
        "FROM ledger.genesis_anchors WHERE anchor_type = 'block07-genesis' "
        "ORDER BY genesis_sequence DESC"
    )
    row = cur.fetchone()
    if not row:
        fail("no block07-genesis anchor in ledger.genesis_anchors — seal requires anchored genesis")
    cols = [c[0] for c in cur.description]
    return dict(zip(cols, row))


def _existing_seal(cur, seal_id: str) -> dict | None:
    cur.execute(
        "SELECT TOP 1 anchor_id, anchor_hash, payload_json, created_at "
        "FROM ledger.genesis_anchors WHERE anchor_type = ? AND anchor_id = ?",
        (ANCHOR_TYPE, seal_id),
    )
    row = cur.fetchone()
    if not row:
        return None
    cols = [c[0] for c in cur.description]
    return dict(zip(cols, row))


def _latest_seal(cur) -> dict | None:
    cur.execute(
        "SELECT TOP 1 anchor_id, anchor_hash, payload_json, created_at "
        "FROM ledger.genesis_anchors WHERE anchor_type = ? "
        "ORDER BY created_at DESC",
        (ANCHOR_TYPE,),
    )
    row = cur.fetchone()
    if not row:
        return None
    cols = [c[0] for c in cur.description]
    return dict(zip(cols, row))


def _lick_sign(payload: str, ts: int) -> str:
    key = keys.resolve_lick_key()
    if not key:
        fail("no LICK key resolvable from env or cluster secret")
    nonce = uuid.uuid4().hex
    import hmac as _hmac

    return _hmac.new(
        key.encode("utf-8"),
        f"{ts}.{nonce}.{payload}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _build_seal_document(
    seal_id: str,
    block07: dict,
    schema_fp: str,
    monetary_digest: str,
    final_arch_digest: str,
    attestation_digest: str,
    correlation_id: str,
    sealed_at: str,
) -> dict:
    material = {
        "systemId": SYSTEM_ID,
        "version": VERSION,
        "masterPromptRev": MASTER_PROMPT_REV,
        "omegaState": OMEGA_STATE,
        "sealId": seal_id,
        "genesisAnchorId": block07["anchor_id"],
        "genesisAnchorHash": block07["anchor_hash"],
        "genesisBlock": int(block07["genesis_block"]),
        "schemaFingerprint": schema_fp,
        "dataAuthority": "mssql-azure-sql",
        "monetaryLayersDigest": monetary_digest,
        "finalArchitectureDigest": final_arch_digest,
        "sovereignAttestationDigest": attestation_digest,
        "signatories": SIGNATORIES,
        "tier": 20,
        "tierName": "OMEGA_CELESTIAL_SOVEREIGN_QUANTUM_SEAL",
        "tier20Services": TIER20_SERVICES,
        "correlationId": correlation_id,
        "sealedAtUtc": sealed_at,
        "runbookId": RUNBOOK_ID,
    }
    omega_hash = _sha256_hex(_canonical_json(material).encode("utf-8"))
    celestial_seal = f"CELESTIAL-SEAL-{omega_hash}"[:48]
    quantum_signature = f"QSIG-OMEGA-{omega_hash}"[:44]
    doc = dict(material)
    doc.update(
        {
            "omegaHash": omega_hash,
            "celestialSeal": celestial_seal,
            "quantumSignature": quantum_signature,
        }
    )
    return doc


def _persist_seal(cur, seal_doc: dict, block07: dict, lick_sig: str) -> dict:
    now = datetime.now(timezone.utc)
    payload_json = _canonical_json(seal_doc)
    fields = {
        "id": str(uuid.uuid4()),
        "anchor_id": seal_doc["sealId"],
        "anchor_type": ANCHOR_TYPE,
        "anchor_hash": seal_doc["omegaHash"],
        "previous_anchor_hash": block07["anchor_hash"],
        "genesis_timestamp": now,
        "genesis_block": int(block07["genesis_block"]),
        "genesis_sequence": int(block07["genesis_sequence"]) + 1,
        "signature_algorithm": "LICK-HMAC-SHA256",
        "signature": lick_sig,
        "signer_identity": "rb-approval-bryan-maiden",
        "signer_public_key_hash": _sha256_hex(
            _canonical_json({"signer": "rb-approval-bryan-maiden",
                             "signatories": SIGNATORIES}).encode("utf-8")
        ),
        "payload_type": "ocsq-eternal-seal",
        "payload_hash": _sha256_hex(payload_json.encode("utf-8")),
        "payload_json": payload_json,
        "vault_id": None,
        "kore_id": None,
        "transaction_id": seal_doc["correlationId"],
        "blockchain_network": block07.get("blockchain_network"),
        "blockchain_tx_hash": block07.get("blockchain_tx_hash"),
        "blockchain_block_number": block07.get("blockchain_block_number"),
        "blockchain_confirmations": None,
        "created_at": now,
    }
    columns = ", ".join(fields)
    placeholders = ", ".join("?" for _ in fields)
    cur.execute(
        f"INSERT INTO ledger.genesis_anchors ({columns}) VALUES ({placeholders})",
        tuple(fields.values()),
    )
    return fields


def _verify_persisted(cur, seal_doc: dict) -> dict:
    """Independent VERIFY leg: re-read the row and recompute every digest.
    Only a byte-exact recomputation emits VERIFIED."""
    cur.execute(
        "SELECT anchor_id, anchor_hash, previous_anchor_hash, payload_hash, "
        "payload_json, signature, signer_identity, signature_algorithm, "
        "genesis_block, genesis_sequence "
        "FROM ledger.genesis_anchors WHERE anchor_type = ? AND anchor_id = ?",
        (ANCHOR_TYPE, seal_doc["sealId"]),
    )
    row = cur.fetchone()
    if not row:
        return {"verified": False, "reason": "persisted seal row not readable"}
    cols = [c[0] for c in cur.description]
    stored = dict(zip(cols, row))

    payload_json = stored["payload_json"] or ""
    recomputed_payload_hash = _sha256_hex(payload_json.encode("utf-8"))
    if recomputed_payload_hash != stored["payload_hash"]:
        return {"verified": False, "reason": "payload_hash mismatch on re-read"}
    stored_doc = json.loads(payload_json)
    material = {
        k: v
        for k, v in stored_doc.items()
        if k not in ("omegaHash", "celestialSeal", "quantumSignature", "lickSignature")
    }
    recomputed_omega = _sha256_hex(_canonical_json(material).encode("utf-8"))
    if recomputed_omega != stored["anchor_hash"]:
        return {"verified": False, "reason": "omegaHash recomputation mismatch"}
    if stored["anchor_hash"] != seal_doc["omegaHash"]:
        return {"verified": False, "reason": "stored anchor_hash != computed omegaHash"}
    if stored["previous_anchor_hash"] != seal_doc["genesisAnchorHash"]:
        return {"verified": False, "reason": "chain linkage to block07 anchor broken"}
    return {
        "verified": True,
        "anchorHash": stored["anchor_hash"],
        "previousAnchorHash": stored["previous_anchor_hash"],
        "genesisSequence": int(stored["genesis_sequence"]),
    }


def _write_evidence(out: dict) -> str:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    digest = _sha256_hex(_canonical_json(out).encode("utf-8"))
    path = EVIDENCE_DIR / f"eternal-seal-{digest[:16]}.json"
    out["evidenceDigest"] = digest
    out["evidenceFile"] = str(path)
    path.write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    return str(path)


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    confirmation = os.environ.get("KORENET_CONFIRMATION_PHRASE", "")
    if confirmation != f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}":
        fail("confirmation phrase invariant violated")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(k) != v for k, v in expected_intent.items()):
        fail("executionIntentObject mismatch")

    execute = bool(parameters.get("execute", False))
    final_arch = _require_hex64(parameters.get("finalArchitectureDigest"), "finalArchitectureDigest")
    attestation = _require_hex64(parameters.get("sovereignAttestationDigest"), "sovereignAttestationDigest")
    seal_id = parameters.get("sealId") or f"ETERNAL-SEAL-{datetime.now(timezone.utc):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:8]}"
    correlation_id = os.environ.get("KORENET_CORRELATION_ID") or uuid.uuid4().hex

    layers_path = REPO_ROOT / MONETARY_LAYERS_FILE
    if not layers_path.is_file():
        fail(f"monetary layers definition not found: {layers_path}")
    monetary_digest = _sha256_hex(layers_path.read_bytes())

    conn = korenet_mssql.connect()
    try:
        cur = conn.cursor()
        block07 = _load_block07_anchor(cur)
        schema_fp = _schema_fingerprint(cur)
        existing = _existing_seal(cur, seal_id)
        if not existing and not parameters.get("sealId"):
            existing = _latest_seal(cur)

        sealed_at = datetime.now(timezone.utc).isoformat()
        seal_doc = _build_seal_document(
            seal_id, block07, schema_fp, monetary_digest,
            final_arch, attestation, correlation_id, sealed_at,
        )

        if existing:
            stored_doc = json.loads(existing["payload_json"] or "{}")
            same_material = (
                stored_doc.get("omegaHash") == seal_doc["omegaHash"]
                and stored_doc.get("genesisAnchorHash") == block07["anchor_hash"]
                and stored_doc.get("finalArchitectureDigest") == final_arch
            )
            verify = _verify_persisted(cur, stored_doc if stored_doc.get("omegaHash") else seal_doc)
            verdict = "SEAL_ALREADY_VERIFIED" if (same_material and verify.get("verified")) else "SEAL_SUPERSEDES_EXISTING"
            out = {
                "status": "NOT_EVIDENCED",
                "verdict": verdict,
                "sealId": existing["anchor_id"],
                "anchorHash": existing["anchor_hash"],
                "existingSealMatchesRequestedMaterial": same_material,
                "reverified": bool(verify.get("verified")),
                "verifyDetail": verify,
                "correlationId": correlation_id,
                "note": "eternal seal is append-only; existing row retained",
            }
            _write_evidence(out)
            print(json.dumps(out))
            return

        if not execute:
            out = {
                "status": "NOT_EVIDENCED",
                "verdict": "DRY_RUN",
                "sealId": seal_id,
                "omegaHash": seal_doc["omegaHash"],
                "celestialSeal": seal_doc["celestialSeal"],
                "quantumSignature": seal_doc["quantumSignature"],
                "genesisAnchorHash": block07["anchor_hash"],
                "schemaFingerprint": schema_fp,
                "monetaryLayersDigest": monetary_digest,
                "correlationId": correlation_id,
                "note": "execute=true required to persist the seal",
            }
            _write_evidence(out)
            print(json.dumps(out))
            return

        # PERSIST leg — append-only insert, single transaction.
        ts = int(datetime.now(timezone.utc).timestamp())
        lick_sig = _lick_sign(_canonical_json(seal_doc), ts)
        seal_doc["lickSignature"] = lick_sig
        fields = _persist_seal(cur, seal_doc, block07, lick_sig)
        conn.commit()

        # VERIFY leg — independent re-read + recompute.
        verify = _verify_persisted(cur, seal_doc)
        if not verify.get("verified"):
            fail("post-persist verification failed", {"verifyDetail": verify})

        out = {
            "status": "NOT_EVIDENCED",
            "verdict": "ETERNAL_SEAL_VERIFIED",
            "sealId": seal_id,
            "omegaHash": seal_doc["omegaHash"],
            "celestialSeal": seal_doc["celestialSeal"],
            "quantumSignature": seal_doc["quantumSignature"],
            "anchorHash": fields["anchor_hash"],
            "previousAnchorHash": fields["previous_anchor_hash"],
            "payloadHash": fields["payload_hash"],
            "genesisAnchorHash": block07["anchor_hash"],
            "schemaFingerprint": schema_fp,
            "monetaryLayersDigest": monetary_digest,
            "finalArchitectureDigest": final_arch,
            "sovereignAttestationDigest": attestation,
            "dataAuthority": "mssql-azure-sql",
            "verifyDetail": verify,
            "correlationId": correlation_id,
            "sealedAtUtc": sealed_at,
        }
        _write_evidence(out)
        print(json.dumps(out))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
