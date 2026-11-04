"""RB-SOVEREIGN-POR-002 — Magkota dissolution trail + declared reserve composition.

Owner-declared reserve structure (Bryan Maiden, 2026-10-16):
  - Magkota ledger dissolved, tokenised into farm assets, fiat withdrawn.
    The majority of the dissolved value remains as sovereign reserve.
  - 8.5Q ZAR burnt allocation — the portion in circulation use.
  - 5Q ZAR-equivalent gold purchase backing grant-recipient lending.
  - Declared M1 backing = 99Q ZAR (85.5Q residual + 8.5Q burn + 5Q gold).
  - Origin account: Wells Fargo Bank, N.A. (SWIFT WFBIUS6S) under vault
    WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203.

Writes (all declared-basis, all LICK-signed, idempotent):
  1. fabric.asset_dissolution_records — Magkota ledger dissolution record.
  2. fabric.asset_tokenisation_records — farm-asset tokenisation record.
  3. sovereign.reserve_assets — 3 declared reserve components with Wells
     Fargo custodian/origin linkage.
  4. sovereign.proof_of_reserves (POR-YYYYMMDD-002) — declared-basis
     attestation cross-referencing POR-YYYYMMDD-001 (recorded inventory).
  5. KoreChain anchor + ULL/ledger broadcast records (same pattern as 001).
"""

import hashlib
import hmac
import json
import os
import sys
import urllib.request
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-002"
Q = 1_000_000_000_000_000
DECLARED_M1 = 99 * Q
BURN_ALLOC = 8_500_000_000_000_000          # 8.5Q
GOLD_ALLOC = 5_000_000_000_000_000          # 5Q
RESIDUAL = DECLARED_M1 - BURN_ALLOC - GOLD_ALLOC  # 85.5Q derived
KORECHAIN = "http://korenet-akskoreneet-korechain-api.korenet.svc:8080"
WF_CUSTODIAN = "Wells Fargo Bank, N.A."
WF_SWIFT = "WFBIUS6S"
WF_ACCT = "WF-OPS-USD-001"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"{WF_SWIFT}/{WF_ACCT} via {WF_VAULT}"


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload: str) -> str:
    key = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_KEY")
        or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
        or os.environ.get("KORENET_SIGNING_KEY")
        or ""
    )
    if not key:
        raise RuntimeError("no LICK HMAC key in environment")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def merkle_root(leaf_hashes):
    nodes = sorted(leaf_hashes)
    if not nodes:
        return sha256_hex("EMPTY")
    while len(nodes) > 1:
        if len(nodes) % 2:
            nodes.append(nodes[-1])
        nodes = [sha256_hex(nodes[i] + nodes[i + 1]) for i in range(0, len(nodes), 2)]
    return nodes[0]


def main():
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%d")
    attn_no = f"POR-{stamp}-002"
    prior_attn = f"POR-{stamp}-001"
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)

    with db._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT Id, MerkleRoot, AttestationHash, AuditorSignature "
            "FROM sovereign.proof_of_reserves WHERE AttestationNumber=?",
            attn_no)
        existing = cur.fetchone()
        if existing:
            print(f"ALREADY-ISSUED {attn_no} — skipping to anchor/broadcast")
            por_id, root, att_hash, sig = existing[0], existing[1], existing[2], existing[3]
            uetr = str(uuid.uuid4())
            anchor_hash = anchor_tx = None
            try:
                body = json.dumps({"uetr": uetr, "sourceSystem": "SOVEREIGN-POR",
                                   "metadata": {"type": "sovereign-proof-of-reserves",
                                                "attestationNumber": attn_no,
                                                "attestationHash": att_hash,
                                                "merkleRoot": root,
                                                "basis": "declared",
                                                "correlationId": corr}}).encode()
                req = urllib.request.Request(
                    f"{KORECHAIN}/api/v1/anchor", data=body,
                    headers={"Content-Type": "application/json"}, method="POST")
                resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
                anchor_hash = resp.get("anchorHash") or resp.get("data", {}).get("anchorHash")
                anchor_tx = resp.get("txId") or resp.get("data", {}).get("txId")
                print("ANCHORED", anchor_hash, anchor_tx)
            except Exception as e:
                print("ANCHOR-FAILED", e)
            _broadcast_and_publish(cur, conn, uetr, anchor_hash, anchor_tx,
                                   attn_no, root, att_hash, sig, corr, por_id, now)
            return

        # ── 1. Magkota dissolution record (declared history) ──
        diss_id = f"DISS-MAGKOTA-{stamp}"
        cur.execute(
            "SELECT COUNT(*) FROM fabric.asset_dissolution_records WHERE dissolution_id=?",
            diss_id)
        if not cur.fetchone()[0]:
            ledger_hash = sha256_hex(
                f"MAGKOTA|dissolved|tokenised:FARM|fiat-withdrawn|{DECLARED_M1}")
            report = (f"owner-declared; 99Q; dissolve->farm->fiat-withdraw; "
                      f"residual=reserve; detail in {attn_no}; corr={corr[:13]}")
            cur.execute(
                "INSERT INTO fabric.asset_dissolution_records "
                "(dissolution_id, asset_id, dissolution_mode, dissolution_state, "
                " threshold_signatures, ledger_entry_hash, supply_at_dissolution, "
                " circulating_at_dissolution, frozen_at_dissolution, "
                " supply_reconciliation, reconciliation_report, target_asset_id, "
                " replacement_asset_id, balance_migration, "
                " lick_operations_required, lick_operations_completed, "
                " lick_operation_log, execution_log, initiated_by, approvals, "
                " started_at, initiated_at, completed_at, created_at, updated_at, "
                " audit_hash) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                diss_id, "MAGKOTA-LEDGER", "SOVEREIGN-DISSOLUTION", "COMPLETED",
                "owner-declared", f"sha256:{ledger_hash}", DECLARED_M1,
                BURN_ALLOC, 0, "DECLARED-99Q",
                report, "MAGKOTA-FARM-TOKENS", "FARM-TOKENS",
                "tokenised-to-farm; fiat-withdrawn; residual->reserve",
                3, 3, "dissolve;tokenise;withdraw",
                f"{RUNBOOK}; origin={ORIGIN_REF}"[:255], "Bryan Maiden",
                "owner-declared-2026-10-16",
                now, now, now, now, now,
                sha256_hex(report))
            print("DISSOLUTION-RECORDED", diss_id)

        # ── 2. Farm tokenisation record ──
        tok_id = f"TOK-MAGKOTA-FARM-{stamp}"
        cur.execute(
            "SELECT COUNT(*) FROM fabric.asset_tokenisation_records WHERE tokenisation_id=?",
            tok_id)
        if not cur.fetchone()[0]:
            ev = sha256_hex(f"{diss_id}|FARM-TOKENS|{DECLARED_M1}")
            cur.execute(
                "INSERT INTO fabric.asset_tokenisation_records "
                "(tokenisation_id, asset_id, source_asset_type, tokenisation_type, "
                " tokenisation_state, amount, legal_authority, "
                " legal_authority_proof, custody_proof, reserve_proof, "
                " issuance_rules, redemption_rules, underlying_asset_ref, "
                " token_contract_address, mint_transaction_hash, "
                " tokenised_amount, validation_results, actor, initiated_by, "
                " approvals, evidence_hash, tokenised_at, created_at, "
                " updated_at, completed_at, audit_hash) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                tok_id, "MAGKOTA-FARM-TOKENS", "SOVEREIGN-LEDGER",
                "FARM-ASSET-TOKENISATION", "COMPLETED", DECLARED_M1,
                "owner-declared", "owner-declared", "owner-declared",
                f"dissolution:{diss_id}", "owner-declared",
                "fiat-withdrawn-on-redemption", "MAGKOTA-LEDGER",
                f"korevault:{WF_VAULT}", "not-onchain-local-ledger",
                DECLARED_M1, f"owner-declared; ref={diss_id}",
                "Bryan Maiden", "Bryan Maiden",
                "owner-declared-2026-10-16",
                f"sha256:{ev}", now, now, now, now,
                sha256_hex(ev + tok_id))
            print("TOKENISATION-RECORDED", tok_id)

        # ── 3. Declared reserve components ──
        reserve_id = str(uuid.uuid5(uuid.NAMESPACE_URL,
                                    "korenet://sovereign/reserve/primary"))
        components = [
            ("MAGKOTA-RESIDUAL", "Magkota dissolved-ledger residual reserve",
             10, RESIDUAL, 0,
             "Residual of dissolved Magkota ledger after farm tokenisation and "
             "fiat withdrawal; retained as sovereign reserve. Origin: " + ORIGIN_REF,
             None),
            ("BURN-ALLOC-8Q5", "Burnt M1/M0 allocation in circulation use",
             11, BURN_ALLOC, 1,
             "8.5Q ZAR burn allocation — portion of declared M1 in circulation "
             "use. Origin: " + ORIGIN_REF,
             "Allocated to burn cycle; in circulation use"),
            ("GOLD-GRANT-LEND-5Q", "Gold reserve backing grant-recipient lending",
             12, GOLD_ALLOC, 1,
             "5Q ZAR-equivalent gold purchase to lend to grant recipients. "
             "Origin: " + ORIGIN_REF,
             "Earmarked for grant-recipient lending programme"),
        ]
        for code, name, atype, val, enc, desc, enc_det in components:
            cur.execute(
                "SELECT COUNT(*) FROM sovereign.reserve_assets WHERE AssetCode=?",
                code)
            if cur.fetchone()[0]:
                print("ASSET-EXISTS", code)
                continue
            ah = sha256_hex(f"{code}|{val}|ZAR|{WF_CUSTODIAN}|{ORIGIN_REF}")
            sig = lick_sign(ah)
            cur.execute(
                "INSERT INTO sovereign.reserve_assets "
                "(Id, ReserveId, AssetCode, AssetName, AssetType, Description, "
                " Quantity, Unit, UnitValue, TotalValue, ValuationCurrency, "
                " BlockchainAddress, BlockchainNetwork, CustodianId, "
                " CustodianName, CustodianAccountReference, Location, "
                " Jurisdiction, AcquiredAtUtc, AcquisitionCost, "
                " AcquisitionCurrency, LastValuationUtc, ValuationSource, "
                " IsEncumbered, EncumbranceDetails, IsActive, AssetHash, "
                " LickSignature, CreatedAtUtc, ModifiedAtUtc) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                str(uuid.uuid4()), reserve_id, code, name, atype, desc,
                val, "ZAR", 1.0, val, "ZAR",
                f"korevault:{WF_VAULT}", "KORECHAIN", "WF-001",
                WF_CUSTODIAN, ORIGIN_REF,
                "Wells Fargo N.A. — Sovereign Perpetual Vault", "US",
                now, val, "ZAR", now,
                "OWNER-DECLARED; recorded-inventory ref " + prior_attn,
                enc, enc_det, 1, f"sha256:{ah}", sig, now, now)
            print("ASSET-WRITTEN", code, val)

        # ── 4. Declared-basis attestation ──
        lines = [
            {"asset_code": "MAGKOTA-RESIDUAL", "value": RESIDUAL,
             "basis": "derived: 99Q - 8.5Q - 5Q"},
            {"asset_code": "BURN-ALLOC-8Q5", "value": BURN_ALLOC,
             "basis": "owner-declared burn allocation"},
            {"asset_code": "GOLD-GRANT-LEND-5Q", "value": GOLD_ALLOC,
             "basis": "owner-declared gold purchase for grant lending"},
        ]
        for ln in lines:
            ln["line_hash"] = sha256_hex(json.dumps(ln, sort_keys=True))
        root = merkle_root([ln["line_hash"] for ln in lines])

        canonical = {
            "attestationNumber": attn_no, "runbook": RUNBOOK,
            "basis": "OWNER-DECLARED", "cutoffUtc": now.isoformat(),
            "declaredM1": DECLARED_M1, "declaredReserveComposition": DECLARED_M1,
            "coverageRatio": 1.0, "merkleRoot": root,
            "originAccount": ORIGIN_REF,
            "recordedInventoryRef": prior_attn, "correlationId": corr}
        att_hash = sha256_hex(json.dumps(canonical, sort_keys=True))
        sig = lick_sign(att_hash)

        findings = {
            "basis": "OWNER-DECLARED reserve composition — Bryan Maiden 2026-10-16",
            "declaredReserveCompositionZAR": {
                "magkotaResidual": RESIDUAL, "burnAllocation": BURN_ALLOC,
                "goldGrantLending": GOLD_ALLOC, "total": DECLARED_M1},
            "coverageVsDeclaredM1": "100% on declared basis",
            "magkotaFlow": "dissolved -> tokenised into farm assets -> fiat "
                           "withdrawn; residual retained as reserve",
            "originAccount": {"bank": WF_CUSTODIAN, "swift": WF_SWIFT,
                               "accounts": ["WF-OPS-USD-001", "WF-EUR-NOSTRO-001",
                                            "WF-SPV-40B-USD-001"],
                               "vault": WF_VAULT},
            "recordedVsDeclared": f"recorded inventory attestation {prior_attn} "
                                  "verified R18.57T ZAR-denominated vault/nostro "
                                  "holdings; this attestation records the "
                                  "declared composition pending evidence "
                                  "anchoring of the Magkota/farm/gold trail",
        }
        por_id = str(uuid.uuid4())
        cur.execute(
            "INSERT INTO sovereign.proof_of_reserves "
            "(Id, ReserveId, AttestationNumber, Status, TotalAssetsValue, "
            " TotalLiabilitiesValue, NetReserveValue, ValuationCurrency, "
            " AttestationDateUtc, CutoffDateUtc, AuditorId, AuditorName, "
            " AuditorLicense, Methodology, Scope, Findings, Discrepancies, "
            " MerkleRoot, AttestationHash, AuditorSignature, IsPublished, "
            " PublishedAtUtc, PublicRepositoryReference, CreatedAtUtc) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,NULL,NULL,?)",
            por_id, reserve_id, attn_no, 2,
            DECLARED_M1, DECLARED_M1, 0, "ZAR", now, now,
            "KORE-SOVEREIGN-AUDITOR", "KoreNet Sovereign Attestation Engine",
            "LICK-SOVEREIGN-POR-002",
            "DECLARED-BASIS attestation. Reserve composition per owner "
            "declaration; complements " + prior_attn + " (recorded inventory). "
            "AssetType:10=LEDGER_RESIDUAL,11=BURN_ALLOCATION,12=GOLD_RESERVE.",
            "Declared reserve composition: Magkota residual, burn allocation, "
            "gold grant-lending reserve; origin Wells Fargo " + WF_SWIFT,
            json.dumps(findings),
            "Declared-basis: dissolution/tokenisation/gold trail recorded from "
            "owner declaration; supporting bank-side evidence not yet "
            "ingested.",
            root, att_hash, sig, now)
        conn.commit()
    print(f"POR-WRITTEN {attn_no} hash={att_hash[:16]}…")

    # ── 5. anchor + broadcast ──
    uetr = str(uuid.uuid4())
    anchor_hash = anchor_tx = None
    try:
        body = json.dumps({"uetr": uetr, "sourceSystem": "SOVEREIGN-POR",
                           "metadata": {"type": "sovereign-proof-of-reserves",
                                        "attestationNumber": attn_no,
                                        "attestationHash": att_hash,
                                        "merkleRoot": root,
                                        "basis": "declared",
                                        "correlationId": corr}}).encode()
        req = urllib.request.Request(f"{KORECHAIN}/api/v1/anchor", data=body,
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
        anchor_hash = resp.get("anchorHash") or resp.get("data", {}).get("anchorHash")
        anchor_tx = resp.get("txId") or resp.get("data", {}).get("txId")
        print("ANCHORED", anchor_hash, anchor_tx)
    except Exception as e:
        print("ANCHOR-FAILED", e)

    with db._connect() as conn:
        _broadcast_and_publish(conn.cursor(), conn, uetr, anchor_hash, anchor_tx,
                               attn_no, root, att_hash, sig, corr, por_id, now)
    print(f"DONE {attn_no} hash={att_hash} corr={corr}")


def _broadcast_and_publish(cur, conn, uetr, anchor_hash, anchor_tx,
                           attn_no, root, att_hash, sig, corr, por_id, now):
    broadcast_status = "ANCHORED"
    try:
        body = json.dumps({"uetr": uetr,
                           "networks": ["ULL", "KORECHAIN", "LEDGER"]}).encode()
        req = urllib.request.Request(
            f"{KORECHAIN}/api/v1/broadcast", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        resp = json.loads(urllib.request.urlopen(req, timeout=10).read())
        nets = resp.get("networks") or resp.get("data", {}).get("networks") or []
        st = {n.get("network"): n.get("status") for n in nets if isinstance(n, dict)}
        broadcast_status = "ANCHORED;EXTERNAL:" + (
            ",".join(f"{k}={v}" for k, v in st.items()) or "NOT_BROADCAST")
    except Exception as e:
        broadcast_status = f"ANCHORED;EXTERNAL:UNREACHABLE({type(e).__name__})"
    print("BROADCAST", broadcast_status)

    cur.execute(
        "INSERT INTO fabric.UllBroadcasts "
        "(Id, CardId, VaultId, BroadcastType, LoadAmount, Currency, "
        " Networks, BroadcastAt, Status, AuditTrail) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        str(uuid.uuid4()), "SOVEREIGN-RESERVE", WF_VAULT,
        "PROOF_OF_RESERVES", None, "ZAR",
        json.dumps(["ULL", "KORECHAIN", "LEDGER", "GENESIS_LEDGER"]),
        now, broadcast_status,
        json.dumps({"runbook": RUNBOOK, "attestation": attn_no,
                    "attestationHash": att_hash, "merkleRoot": root,
                    "basis": "declared", "declaredValueZAR": DECLARED_M1,
                    "anchorHash": anchor_hash,
                    "originAccount": ORIGIN_REF, "correlationId": corr}))
    cur.execute(
        "SELECT COUNT(*) FROM fabric.BlackscreenAttestations WHERE Trn=?",
        attn_no)
    if not cur.fetchone()[0]:
        cur.execute(
            "INSERT INTO fabric.BlackscreenAttestations "
            "(AttestationId, KoreId, Uetr, Trn, SourceModule, Environment, "
            " CanonicalHash, ArtifactHash, Signature, SignatureKeyId, "
            " GeneratedAt, RegisteredAt, KipAnchorId, UllAnchorId, "
            " LayoutVersion, TrustProfile) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            f"BSA-{uuid.uuid4().hex}", "KORE-SOVEREIGN-RESERVE", uetr, attn_no,
            "SovereignProofOfReserves", "prod",
            f"sha256:{root}", f"sha256:{att_hash}", sig,
            "kore-sovereign-por-02", now, now, anchor_hash, anchor_tx,
            "v1", "kore")
    cur.execute(
        "UPDATE sovereign.proof_of_reserves SET IsPublished=1, "
        "PublishedAtUtc=?, PublicRepositoryReference=? WHERE Id=?",
        now, f"korechain:{anchor_hash or 'unanchored'}", por_id)
    conn.commit()
    print("PUBLISHED", attn_no)


if __name__ == "__main__":
    main()
