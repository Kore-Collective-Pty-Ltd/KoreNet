"""RB-SOVEREIGN-POR-008 — FNB declared allocation correction (2×50B + 29.9M).

Owner correction (2026-10-17): FNB's declared stabilisation is not the
flat ~250B placeholder — it is 2 × R50B placements plus a R29.9M tail at
the FNB rand account (FIRNZAJJ, Kore Chain Pty Ltd 63193784006).

Actions:
  1. Retire STAB-FIRNZAJJ-DECL (250B placeholder) — non-destructive.
  2. Write declared rows: STAB-FIRNZAJJ-DECL-A / -B (50B each) and
     STAB-FIRNZAJJ-TAIL-29M9 (29.9M).
  3. Immutable link evidence to the Wells Fargo origin for each.

Idempotent on AssetCode. ZAR, OWNER-DECLARED.
"""

import hashlib
import hmac
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-008"
WF_SWIFT, WF_ACCT = "WFBIUS6S", "WF-OPS-USD-001"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"{WF_SWIFT}/{WF_ACCT} via {WF_VAULT}"
RESERVE_ID = str(uuid.uuid5(uuid.NAMESPACE_URL,
                            "korenet://sovereign/reserve/primary"))
FNB_ACCT = "63193784006"
FNB_BANK = "First National Bank"
FNB_REF = f"FIRNZAJJ/{FNB_ACCT}"


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload):
    key = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
           or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
           or os.environ.get("KORENET_SIGNING_KEY") or "")
    if not key:
        raise RuntimeError("no LICK HMAC key")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def main():
    now = datetime.now(timezone.utc)
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)

    with db._connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE sovereign.reserve_assets SET IsActive=0, DisposedAtUtc=?, "
            "DisposalReason=?, ModifiedAtUtc=? "
            "WHERE AssetCode='STAB-FIRNZAJJ-DECL' AND IsActive=1",
            now, f"corrected per owner: actual FNB allocation = 2x50B + 29.9M "
                 f"({RUNBOOK})", now)
        print("retired flat FNB decl:", cur.rowcount)

        legs = [
            ("STAB-FIRNZAJJ-DECL-A", "FNB declared placement leg A", 50_000_000_000),
            ("STAB-FIRNZAJJ-DECL-B", "FNB declared placement leg B", 50_000_000_000),
            ("STAB-FIRNZAJJ-TAIL-29M9", "FNB declared tail 29.9M", 29_900_000),
        ]
        for code, name, val in legs:
            cur.execute("SELECT COUNT(*) FROM sovereign.reserve_assets "
                        "WHERE AssetCode=?", code)
            if cur.fetchone()[0]:
                print("EXISTS", code)
                continue
            desc = (f"Declared FNB stabilisation placement at {FNB_BANK} "
                    f"({FNB_REF}) — {name}; declared M1 reserve spread "
                    f"component. Origin: {ORIGIN_REF}")
            ah = sha256_hex(f"{code}|{val}|ZAR|{FNB_REF}|{ORIGIN_REF}")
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
                str(uuid.uuid4()), RESERVE_ID, code, name, 15, desc,
                val, "ZAR", 1.0, val, "ZAR", f"korevault:{WF_VAULT}",
                "KORECHAIN", "FIRNZAJJ", FNB_BANK, FNB_ACCT,
                "First National Bank correspondent", "ZA", now, val, "ZAR",
                now, "OWNER-DECLARED", 1,
                "FNB declared stabilisation; detail under M1-VAULT-HELD", 1,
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
                f"{FNB_BANK} {name} R{val:,.0f} linked to Wells origin "
                f"{WF_ACCT}"[:255],
                f"{RUNBOOK}; owner-corrected FNB allocation"[:255],
                "runbook-in-pod", corr, f"sha256:{ev}", 1,
                datetime(2127, 1, 1, tzinfo=timezone.utc), now)
            print("WRITTEN", code, val)
        conn.commit()
    print(f"FNB-CORRECTED corr={corr}")


if __name__ == "__main__":
    main()
