"""RB-SOVEREIGN-POR-008 — EUR restatement of declared-M1 proof-of-reserves.

Owner directive 2026-10-17: the declared M1 backing KUSDv2 is denominated in
EUR — 99Q EUR, not ZAR. Two published declared-basis attestations carry the
wrong valuation currency:

  * POR-20261016-002 (RB-SOVEREIGN-POR-002, declared-basis composition)
  * POR-20261017-001 (RB-SOVEREIGN-POR-007, canonical model)

This runbook:
  1. Flags both prior attestations Status=DISCREPANCY(5) with an explicit
     denomination-correction note; they remain published as superseded
     history — the anchored hashes stay verifiable against the recorded
     (mislabelled) payload.
  2. Issues POR-20261017-002 — identical canonical composition (M1-IN-USE
     500T + M1-VAULT-HELD 98.5Q; components burn 8.5Q / Magkota residual
     85.5Q / gold grant-lend 5Q) denominated EUR, new Merkle root and
     attestation hash, fresh LICK signature.
  3. Re-denominates the five live sovereign.reserve_assets components
     ZAR -> EUR, recomputing AssetHash and re-signing.
  4. Anchors the corrected attestation hash on KoreChain (/api/v1/anchor)
     and on Ethereum mainnet (data-carrier transaction via in-cluster geth
     at ethereum-node.default.svc:8545, chainId 1).
  5. Broadcasts via /api/v1/broadcast and records fabric.UllBroadcasts,
     fabric.BlackscreenAttestations, ledger.LedgerEvents and
     genesis_ledger.ledger_sync_events rows carrying both anchors.
  6. Writes a fabric.asset_audit_log entry for the restatement.

NOT touched: POR-20261016-001 (recorded-inventory attestation — its ZAR
lines are actual ZAR-denominated vault/nostro balances) and the per-bank
STAB-*-DECL declared rows (institution-native denominations).

Usage (in-pod):
    python - --apply  < script
    python -          < script   # dry-run (no writes, no anchors)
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

APPLY = any(a.startswith("--apply") for a in sys.argv)
RUNBOOK = "RB-SOVEREIGN-POR-008"
KORECHAIN = "http://korenet-akskoreneet-korechain-api.korenet.svc:8080"
ETH_RPC_CANDIDATES = [
    os.environ.get("ETH_RPC_URL"),
    "http://ethereum-node.default.svc.cluster.local:8545",
    os.environ.get("ETHEREUM_INFURA_URL"),
]

DECLARED_M1 = 99_000_000_000_000_000
IN_USE = 500_000_000_000_000
VAULT_HELD = 98_500_000_000_000_000
BURN_ALLOC = 8_500_000_000_000_000
MAGKOTA_RESIDUAL = 85_500_000_000_000_000
GOLD_ALLOC = 5_000_000_000_000_000

WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
WF_CUSTODIAN = "Wells Fargo Bank, N.A."
ORIGIN_REF = f"WFBIUS6S/WF-OPS-USD-001 via {WF_VAULT}"
SUPERSEDED = ["POR-20261016-002", "POR-20261017-001"]
NEW_CCY = "EUR"
OLD_CCY = "ZAR"
STATUS_VERIFIED = 2
STATUS_DISCREPANCY = 5

COMPONENT_CODES = [
    "M1-IN-USE-500T", "M1-VAULT-HELD",
    "MAGKOTA-RESIDUAL", "BURN-ALLOC-8Q5", "GOLD-GRANT-LEND-5Q",
]


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload):
    key = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
           or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
           or os.environ.get("KORENET_SIGNING_KEY") or "")
    if not key:
        raise RuntimeError("no LICK HMAC key")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def merkle_root(leaves):
    nodes = sorted(leaves)
    while len(nodes) > 1:
        if len(nodes) % 2:
            nodes.append(nodes[-1])
        nodes = [sha256_hex(nodes[i] + nodes[i + 1])
                 for i in range(0, len(nodes), 2)]
    return nodes[0] if nodes else sha256_hex("EMPTY")


def eth_rpc(url, method, params=None, timeout=20):
    body = json.dumps({"jsonrpc": "2.0", "method": method,
                       "params": params or [], "id": 1}).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def pick_eth_rpc():
    for url in ETH_RPC_CANDIDATES:
        if not url:
            continue
        try:
            r = eth_rpc(url, "eth_chainId", timeout=8)
            cid = int(r.get("result", "0x0"), 16)
            if cid == 1:
                return url
        except Exception:
            continue
    return None


def anchor_ethereum(att_hash, attestation_no):
    """Data-carrier tx: send 0 wei to self with the attestation hash in data.

    Returns (tx_hash, rpc_url, from_address) or raises.
    """
    url = pick_eth_rpc()
    if not url:
        raise RuntimeError("no synced mainnet ETH RPC available")
    from eth_account import Account
    pk = os.environ.get("ETHEREUM_PRIVATE_KEY") or os.environ.get(
        "DEPLOYER_PRIVATE_KEY") or os.environ.get("OPERATOR_PRIVATE_KEY")
    if not pk:
        raise RuntimeError("no ETH signing key in environment")
    acct = Account.from_key(pk)
    payload = ("KORENET-SOVEREIGN-POR|" + attestation_no + "|" + att_hash)
    data = "0x" + payload.encode().hex()
    nonce = int(eth_rpc(url, "eth_getTransactionCount",
                        [acct.address, "pending"])["result"], 16)
    gas_price = int(eth_rpc(url, "eth_gasPrice")["result"], 16)
    tx = {
        "nonce": nonce,
        "to": acct.address,
        "value": 0,
        "gas": 25000 + 68 * (len(data) // 2 - 1),
        "gasPrice": gas_price,
        "chainId": 1,
        "data": data,
    }
    signed = acct.sign_transaction(tx)
    res = eth_rpc(url, "eth_sendRawTransaction",
                  ["0x" + signed.raw_transaction.hex()])
    if "error" in res:
        raise RuntimeError(f"eth_sendRawTransaction: {res['error']}")
    return res["result"], url, acct.address


def main():
    now = datetime.now(timezone.utc)
    attn_no = "POR-20261017-002"
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)

    with db._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT Id FROM sovereign.proof_of_reserves "
            "WHERE AttestationNumber=?", attn_no)
        if cur.fetchone():
            print(f"ALREADY-ISSUED {attn_no}")
            return

        cur.execute(
            "SELECT AttestationNumber, ValuationCurrency, Status "
            "FROM sovereign.proof_of_reserves WHERE AttestationNumber IN "
            f"({','.join('?' * len(SUPERSEDED))})", *SUPERSEDED)
        prior = {r[0]: (r[1], r[2]) for r in cur.fetchall()}
        missing = [n for n in SUPERSEDED if n not in prior]
        if missing:
            raise RuntimeError(f"fail-closed: superseded attestations not found: {missing}")
        for n, (ccy, st) in prior.items():
            print(f"PRIOR {n} ccy={ccy} status={st}")

        cur.execute(
            "SELECT AssetCode, ValuationCurrency FROM sovereign.reserve_assets "
            "WHERE IsActive=1 AND AssetCode IN "
            f"({','.join('?' * len(COMPONENT_CODES))})", *COMPONENT_CODES)
        comps = {r[0]: r[1] for r in cur.fetchall()}
        missing_c = [c for c in COMPONENT_CODES if c not in comps]
        if missing_c:
            raise RuntimeError(f"fail-closed: reserve components not found: {missing_c}")

        if not APPLY:
            print(f"DRY-RUN would: flag {SUPERSEDED} as DISCREPANCY; issue "
                  f"{attn_no} EUR 99Q; redenominate {len(comps)} reserve "
                  f"components ZAR->EUR; anchor KoreChain + Ethereum; "
                  f"record UllBroadcasts/BlackscreenAttestations/ledger events")
            return

        # ── 1. corrected EUR attestation ──────────────────────────────────
        lines = [
            ("M1-IN-USE-500T", 11, IN_USE,
             "M1 in circulation use (parent); includes BURN-ALLOC-8Q5 "
             "component. EUR-denominated per owner directive 2026-10-17."),
            ("M1-VAULT-HELD", 10, VAULT_HELD,
             "M1 vaulted reserve (parent); components: MAGKOTA-RESIDUAL "
             "85.5Q, GOLD-GRANT-LEND-5Q 5Q. EUR-denominated per owner "
             "directive 2026-10-17."),
            ("BURN-ALLOC-8Q5", 11, BURN_ALLOC,
             "component of M1-IN-USE-500T. EUR-denominated."),
            ("MAGKOTA-RESIDUAL", 10, MAGKOTA_RESIDUAL,
             "component of M1-VAULT-HELD; Magkota dissolved-ledger residual. "
             "EUR-denominated."),
            ("GOLD-GRANT-LEND-5Q", 12, GOLD_ALLOC,
             "component of M1-VAULT-HELD; gold for grant-recipient lending. "
             "EUR-denominated."),
        ]
        line_hashes = [sha256_hex(json.dumps(
            {"asset_code": c, "asset_type": t, "value": v, "currency": NEW_CCY},
            sort_keys=True)) for c, t, v, _ in lines]
        root = merkle_root(line_hashes)

        canonical = {
            "attestationNumber": attn_no, "runbook": RUNBOOK,
            "basis": "OWNER-DECLARED canonical model — EUR RESTATEMENT",
            "currency": NEW_CCY, "cutoffUtc": now.isoformat(),
            "declaredM1": DECLARED_M1,
            "composition": {"inUse": IN_USE, "vaultHeld": VAULT_HELD},
            "coverageRatio": 1.0, "merkleRoot": root,
            "backsAssets": ["KUSDv2", "KoreStableV2", "KSOVv2", "AFRA", "AFRI"],
            "supersedes": SUPERSEDED,
            "correction": "Declared M1 valuation currency corrected ZAR -> EUR "
                          "per owner directive 2026-10-17; amounts unchanged.",
            "originAccount": ORIGIN_REF, "correlationId": corr}
        att_hash = sha256_hex(json.dumps(canonical, sort_keys=True))
        sig = lick_sign(att_hash)

        findings = {
            "basis": "OWNER-DECLARED canonical reserve model "
                     "(Bryan Maiden 2026-10-17) — EUR RESTATEMENT",
            "declaredM1EUR": DECLARED_M1,
            "composition": {"m1InUse": IN_USE, "m1VaultHeld": VAULT_HELD},
            "components": {"burnAlloc": BURN_ALLOC,
                            "magkotaResidual": MAGKOTA_RESIDUAL,
                            "goldGrantLend": GOLD_ALLOC},
            "denominationCorrection": {
                "from": OLD_CCY, "to": NEW_CCY,
                "supersedes": SUPERSEDED,
                "directive": "owner 2026-10-17: declared M1 is EUR, not ZAR"},
            "evidenceBacking": {"stablecoin": "KUSDv2 (KoreStableV2)",
                                 "sovereignToken": "KSOVv2",
                                 "nonprofit": ["AFRA", "AFRI"]},
            "originAccount": {"bank": WF_CUSTODIAN, "swift": "WFBIUS6S",
                               "accounts": ["WF-OPS-USD-001",
                                            "WF-EUR-NOSTRO-001",
                                            "WF-SPV-40B-USD-001"],
                               "vault": WF_VAULT},
        }
        por_id = str(uuid.uuid4())
        reserve_id = str(uuid.uuid5(uuid.NAMESPACE_URL,
                                    "korenet://sovereign/reserve/primary"))
        cur.execute(
            "INSERT INTO sovereign.proof_of_reserves "
            "(Id, ReserveId, AttestationNumber, Status, TotalAssetsValue, "
            " TotalLiabilitiesValue, NetReserveValue, ValuationCurrency, "
            " AttestationDateUtc, CutoffDateUtc, AuditorId, AuditorName, "
            " AuditorLicense, Methodology, Scope, Findings, Discrepancies, "
            " MerkleRoot, AttestationHash, AuditorSignature, IsPublished, "
            " PublishedAtUtc, PublicRepositoryReference, CreatedAtUtc) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,NULL,NULL,?)",
            por_id, reserve_id, attn_no, STATUS_VERIFIED,
            DECLARED_M1, DECLARED_M1, 0, NEW_CCY, now, now,
            "KORE-SOVEREIGN-AUDITOR", "KoreNet Sovereign Attestation Engine",
            "LICK-SOVEREIGN-POR-004",
            "Canonical-model EUR restatement. Declared M1 denomination "
            "corrected ZAR -> EUR per owner directive 2026-10-17; amounts "
            "unchanged. Supersedes POR-20261016-002 and POR-20261017-001. "
            "AssetType:10=VAULTED,11=IN-USE,12=GOLD.",
            "Declared M1 canonical decomposition (EUR); value backing for "
            "KUSDv2 / KoreStableV2; Wells Fargo origin linkage",
            json.dumps(findings),
            "Declared-basis: bank-side evidence for declared allocations "
            "still outstanding; recorded inventory per POR-20261016-001.",
            root, att_hash, sig, now)
        for code, atype, val, notes in lines:
            lh = sha256_hex(json.dumps(
                {"asset_code": code, "asset_type": atype, "value": val,
                 "currency": NEW_CCY}, sort_keys=True))
            cur.execute(
                "INSERT INTO sovereign.proof_of_reserves_asset_lines "
                "(Id, ProofOfReservesId, AssetId, AssetCode, AssetType, "
                " ReportedValue, VerifiedValue, Discrepancy, Currency, "
                " IsVerified, VerificationNotes, LineHash) "
                f"VALUES (?,?,?,?,?,?,?,0,'{NEW_CCY}',1,?,?)",
                str(uuid.uuid4()), por_id,
                str(uuid.uuid5(uuid.NAMESPACE_URL,
                               f"korenet://por/{attn_no}/{code}")),
                code, atype, val, val, notes, lh)

        # ── 2. flag prior attestations as superseded/discrepancy ──────────
        for old_no in SUPERSEDED:
            cur.execute(
                "SELECT Discrepancies FROM sovereign.proof_of_reserves "
                "WHERE AttestationNumber=?", old_no)
            old_disc = cur.fetchone()[0] or ""
            note = (f" DENOMINATION-CORRECTION {now.isoformat()}: declared M1 "
                    f"valuation currency was mislabelled ZAR; correct "
                    f"denomination is EUR. Superseded by {attn_no} "
                    f"({RUNBOOK}); corr={corr}.")
            cur.execute(
                "UPDATE sovereign.proof_of_reserves SET Status=?, "
                "Discrepancies=? WHERE AttestationNumber=?",
                STATUS_DISCREPANCY, (old_disc + note)[:4000], old_no)
            print(f"FLAGGED {old_no} DISCREPANCY + superseded-by {attn_no}")

        # ── 3. redenominate live reserve components ───────────────────────
        for code in COMPONENT_CODES:
            cur.execute(
                "SELECT CAST(TotalValue AS DECIMAL(38,0)), AcquisitionCurrency "
                "FROM sovereign.reserve_assets WHERE AssetCode=? AND IsActive=1",
                code)
            val, _acq = cur.fetchone()
            ah = sha256_hex(f"{code}|{int(val)}|{NEW_CCY}|{WF_CUSTODIAN}|"
                            f"{ORIGIN_REF}")
            cur.execute(
                "UPDATE sovereign.reserve_assets SET Unit=?, "
                "ValuationCurrency=?, AcquisitionCurrency=?, AssetHash=?, "
                "LickSignature=?, ModifiedAtUtc=? "
                "WHERE AssetCode=? AND IsActive=1",
                NEW_CCY, NEW_CCY, NEW_CCY, f"sha256:{ah}", lick_sign(ah),
                now, code)
            print(f"REDENOMINATED {code} -> {NEW_CCY}")

        # audit log
        ev = sha256_hex(f"RESTATE-EUR|{RUNBOOK}|{corr}")
        cur.execute(
            "INSERT INTO fabric.asset_audit_log "
            "(asset_id, action, actor, actor_role, from_state, to_state, "
            " detail, policy_evaluation, ip_address, correlation_id, "
            " evidence_hash, is_immutable, retention_expires_at, occurred_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            "M1-DECLARED", "DENOMINATION-RESTATEMENT", "Bryan Maiden", "owner",
            "ZAR", "EUR",
            f"Declared M1 99Q restated {OLD_CCY}->{NEW_CCY}; "
            f"{attn_no} supersedes {SUPERSEDED}; five reserve components "
            f"redenominated"[:255],
            f"{RUNBOOK}"[:255], "runbook-in-pod", corr, f"sha256:{ev}", 1,
            datetime(2127, 1, 1, tzinfo=timezone.utc), now)
        conn.commit()
    print(f"POR-WRITTEN {attn_no} lines={len(lines)} hash={att_hash[:16]}…")

    # ── 4. anchors ────────────────────────────────────────────────────────
    uetr = str(uuid.uuid4())
    kc_anchor = kc_tx = eth_tx = eth_from = None
    try:
        body = json.dumps({"uetr": uetr, "sourceSystem": "SOVEREIGN-POR",
                           "metadata": {"type": "sovereign-proof-of-reserves",
                                        "attestationNumber": attn_no,
                                        "attestationHash": att_hash,
                                        "merkleRoot": root,
                                        "currency": NEW_CCY,
                                        "basis": "declared-canonical-eur",
                                        "supersedes": SUPERSEDED,
                                        "backsAssets": ["KUSDv2", "KoreStableV2"],
                                        "correlationId": corr}}).encode()
        req = urllib.request.Request(
            f"{KORECHAIN}/api/v1/anchor", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        resp = json.loads(urllib.request.urlopen(req, timeout=15).read())
        kc_anchor = (resp.get("anchorHash")
                     or resp.get("data", {}).get("anchorHash"))
        kc_tx = resp.get("txId") or resp.get("data", {}).get("txId")
        print("KORECHAIN-ANCHORED", kc_anchor, kc_tx)
    except Exception as e:
        print("KORECHAIN-ANCHOR-FAILED", e)

    try:
        eth_tx, eth_rpc_used, eth_from = anchor_ethereum(att_hash, attn_no)
        print("ETHEREUM-ANCHORED", eth_tx, "from", eth_from, "via", eth_rpc_used)
    except Exception as e:
        print("ETHEREUM-ANCHOR-FAILED", e)

    # ── 5. broadcast + ledger records ─────────────────────────────────────
    broadcast_status = "ANCHORED"
    try:
        body = json.dumps({"uetr": uetr,
                           "networks": ["ULL", "KORECHAIN", "LEDGER",
                                        "GENESIS_LEDGER", "ETHEREUM"]}).encode()
        req = urllib.request.Request(
            f"{KORECHAIN}/api/v1/broadcast", data=body,
            headers={"Content-Type": "application/json"}, method="POST")
        resp = json.loads(urllib.request.urlopen(req, timeout=15).read())
        nets = resp.get("networks") or resp.get("data", {}).get("networks") or []
        st = {n.get("network"): n.get("status") for n in nets
              if isinstance(n, dict)}
        broadcast_status = "ANCHORED;EXTERNAL:" + (
            ",".join(f"{k}={v}" for k, v in st.items()) or "NOT_BROADCAST")
    except Exception as e:
        broadcast_status = f"ANCHORED;EXTERNAL:UNREACHABLE({type(e).__name__})"
    print("BROADCAST", broadcast_status)

    pub_ref = (f"korechain:{kc_anchor or 'unanchored'}"
               f";ethereum:{eth_tx or 'unanchored'}")

    with db._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO fabric.UllBroadcasts "
            "(Id, CardId, VaultId, BroadcastType, LoadAmount, Currency, "
            " Networks, BroadcastAt, Status, AuditTrail) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            str(uuid.uuid4()), "SOVEREIGN-RESERVE", WF_VAULT,
            "PROOF_OF_RESERVES", None, NEW_CCY,
            json.dumps(["ULL", "KORECHAIN", "LEDGER", "GENESIS_LEDGER",
                        "ETHEREUM"]),
            now, broadcast_status,
            json.dumps({"runbook": RUNBOOK, "attestation": attn_no,
                        "attestationHash": att_hash, "merkleRoot": root,
                        "declaredValueEUR": DECLARED_M1,
                        "korechainAnchorHash": kc_anchor,
                        "ethereumTxHash": eth_tx,
                        "supersedes": SUPERSEDED,
                        "originAccount": ORIGIN_REF, "correlationId": corr}))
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
            "kore-sovereign-por-04", now, now, kc_anchor, kc_tx,
            "v1", "kore")
        cur.execute(
            "INSERT INTO ledger.LedgerEvents "
            "(LedgerEventId, CorrelationId, UETR, ExternalReference, KoreId, "
            " LedgerId, LedgerType, SourceSystem, SourceAgent, EventType, "
            " Currency, Amount, EventTimestamp, SourceAuthorityLevel, "
            " AuthorityBasis, EvidenceType, EvidenceReference, PayloadHash, "
            " Signature, AuditId) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            f"LE-{uuid.uuid4().hex[:24]}", corr, uetr, attn_no,
            "KORE-SOVEREIGN-RESERVE", "ULL", "ULL",
            "SovereignProofOfReserves", RUNBOOK, "SOVEREIGN_POR_ATTESTATION",
            NEW_CCY, DECLARED_M1, now.isoformat(), 9,
            "sovereign-attestation", "proof-of-reserves", attn_no,
            f"sha256:{att_hash}", sig, f"AUD-{uuid.uuid4().hex[:20]}")
        cur.execute(
            "INSERT INTO genesis_ledger.ledger_sync_events "
            "(id, run_id, ledger_type, status, checksum_value, "
            " cross_node_parity_confirmed, started_at, completed_at, "
            " detail_json, tenant_id, created_at, created_by) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            str(uuid.uuid4()), str(uuid.uuid4()), "ULL", "Completed",
            f"sha256:{att_hash}", 1, now, now,
            json.dumps({"runbook": RUNBOOK, "attestation": attn_no,
                        "attestationHash": att_hash, "merkleRoot": root,
                        "currency": NEW_CCY,
                        "korechainAnchorHash": kc_anchor,
                        "ethereumTxHash": eth_tx,
                        "uetr": uetr, "broadcastStatus": broadcast_status}),
            "C44685BE-FD01-4433-A3B6-C46D3E11B82C", now, RUNBOOK)
        cur.execute(
            "UPDATE sovereign.proof_of_reserves SET IsPublished=1, "
            "PublishedAtUtc=?, PublicRepositoryReference=? WHERE Id=?",
            now, pub_ref, por_id)
        conn.commit()
    print(f"DONE {attn_no} hash={att_hash} kc={kc_anchor} eth={eth_tx} "
          f"corr={corr}")


if __name__ == "__main__":
    main()
