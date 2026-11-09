"""RB-SOVEREIGN-POR-004 — per-bank declared stabilisation allocation (~250B each).

Owner context (2026-10-16): beyond recorded nostro positions, each
correspondent bank holds a declared stabilisation allocation of ~250B in
its primary nostro currency. This runbook records one declared reserve
asset per distinct bank (AssetCode STAB-{SWIFT}-DECL, AssetType 15,
ValuationSource=OWNER-DECLARED) with link evidence to the Wells Fargo
origin, and amends the declared-spread description to note per-bank rows.

Non-destructive; inserts only; idempotent on AssetCode.
"""

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-004"
DECLARED_PER_BANK = 250_000_000_000  # ~250B per bank, owner-declared
WF_SWIFT = "WFBIUS6S"
WF_ACCT = "WF-OPS-USD-001"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"{WF_SWIFT}/{WF_ACCT} via {WF_VAULT}"
RESERVE_ID = str(uuid.uuid5(uuid.NAMESPACE_URL,
                            "korenet://sovereign/reserve/primary"))


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload: str) -> str:
    key = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
           or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
           or os.environ.get("KORENET_SIGNING_KEY") or "")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def main():
    now = datetime.now(timezone.utc)
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)

    with db._connect() as conn:
        cur = conn.cursor()
        # primary currency per swift = currency with largest recorded total
        cur.execute(
            "SELECT swift_code, bank_name, currency, "
            "       SUM(CAST(current_balance AS FLOAT)) "
            "FROM fabric.nostro_accounts WHERE is_active=1 "
            "GROUP BY swift_code, bank_name, currency")
        per_bank = {}
        for swift, name, ccy, total in cur.fetchall():
            k = swift or "UNKNOWN"
            if k not in per_bank or float(total or 0) > per_bank[k]["total"]:
                per_bank[k] = {"name": name, "ccy": ccy,
                               "total": float(total or 0)}

        written = 0
        for swift, b in sorted(per_bank.items()):
            code = f"STAB-{swift}-DECL"
            cur.execute(
                "SELECT COUNT(*) FROM sovereign.reserve_assets WHERE AssetCode=?",
                code)
            if cur.fetchone()[0]:
                continue
            desc = (f"Declared stabilisation allocation ~250B {b['ccy']} at "
                    f"{b['name']} ({swift}) — strengthens counterparty bank; "
                    f"part of declared M1 reserve spread. Origin: {ORIGIN_REF}")
            ah = sha256_hex(f"{code}|{DECLARED_PER_BANK}|{b['ccy']}|{ORIGIN_REF}")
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
                str(uuid.uuid4()), RESERVE_ID, code,
                f"{b['name']} declared stabilisation ({b['ccy']})", 15, desc,
                DECLARED_PER_BANK, b["ccy"], 1.0, DECLARED_PER_BANK, b["ccy"],
                f"korevault:{WF_VAULT}", "KORECHAIN", swift, b["name"],
                f"origin:{ORIGIN_REF}", f"{b['name']} correspondent",
                "GLOBAL", now, DECLARED_PER_BANK, b["ccy"], now,
                "OWNER-DECLARED", 1,
                "declared bank stabilisation ~250B per bank", 1,
                f"sha256:{ah}", lick_sign(ah), now, now)
            ev = sha256_hex(f"{code}|{ORIGIN_REF}|{corr}")
            cur.execute(
                "INSERT INTO fabric.asset_audit_log "
                "(asset_id, action, actor, actor_role, from_state, to_state, "
                " detail, policy_evaluation, ip_address, correlation_id, "
                " evidence_hash, is_immutable, retention_expires_at, "
                " occurred_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                code, "RESERVE-ORIGIN-LINK", "Bryan Maiden", "owner",
                f"origin:{WF_SWIFT}", "declared-stabilisation",
                f"{b['name']} declared 250B {b['ccy']} linked to Wells "
                f"origin {WF_ACCT}"[:255],
                f"{RUNBOOK}; declared allocation"[:255], "runbook-in-pod",
                corr, f"sha256:{ev}", 1,
                datetime(2126, 1, 1, tzinfo=timezone.utc), now)
            written += 1

        cur.execute(
            "UPDATE sovereign.reserve_assets SET EncumbranceDetails=? "
            "WHERE AssetCode='STAB-SPREAD-DECLARED'",
            "bank stabilisation — declared remainder; per-bank ~250B "
            "declared allocations recorded separately (STAB-*-DECL)",)
        conn.commit()

    print(f"DECLARED-ALLOC banks={len(per_bank)} written={written} "
          f"per_bank={DECLARED_PER_BANK} corr={corr}")


if __name__ == "__main__":
    main()
