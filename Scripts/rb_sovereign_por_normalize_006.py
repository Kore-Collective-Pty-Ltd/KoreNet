"""RB-SOVEREIGN-POR-006 — normalize reserve_assets into canonical decomposition.

Canonical model (owner-directed, 2026-10-17):

  Declared M1 (99Q ZAR)
  ├─ M1-IN-USE-500T          500T   in circulation use
  │   └─ BURN-ALLOC-8Q5       8.5Q  burnt allocation (component)
  └─ M1-VAULT-HELD          98.5Q   vaulted, spread across banks
      ├─ MAGKOTA-RESIDUAL   85.5Q   dissolved-ledger residual (component)
      ├─ GOLD-GRANT-LEND-5Q   5Q    gold for grant lending (component)
      ├─ STAB-*-DECL        250B×62 declared per-bank allocations (detail)
      └─ STAB-*-{CCY}       60 rows recorded nostro placements (evidence)

Retired: STAB-SPREAD-DECLARED (98.98Q aggregate overlapped M1-VAULT-HELD).
Retirement is non-destructive: IsActive=0 + DisposalReason, no deletes.
"""

import hashlib
import hmac
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-006"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"WFBIUS6S/WF-OPS-USD-001 via {WF_VAULT}"


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def main():
    now = datetime.now(timezone.utc)
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)

    with db._connect() as conn:
        cur = conn.cursor()

        # 1. retire the overlapping aggregate (non-destructive)
        cur.execute(
            "UPDATE sovereign.reserve_assets SET IsActive=0, DisposedAtUtc=?, "
            "DisposalReason=?, ModifiedAtUtc=? "
            "WHERE AssetCode='STAB-SPREAD-DECLARED' AND IsActive=1",
            now,
            "superseded: folded into canonical M1-VAULT-HELD decomposition "
            f"({RUNBOOK})", now)
        print("retired STAB-SPREAD-DECLARED:", cur.rowcount)

        # 2. mark component parentage
        updates = [
            ("BURN-ALLOC-8Q5",
             "in circulation use; component of M1-IN-USE-500T"),
            ("GOLD-GRANT-LEND-5Q",
             "component of M1-VAULT-HELD; earmarked grant-recipient lending"),
            ("MAGKOTA-RESIDUAL", None),
        ]
        for code, enc in updates:
            if enc:
                cur.execute(
                    "UPDATE sovereign.reserve_assets SET EncumbranceDetails=?, "
                    "ModifiedAtUtc=? WHERE AssetCode=?", enc, now, code)
            else:
                cur.execute(
                    "UPDATE sovereign.reserve_assets SET Description=?, "
                    "ModifiedAtUtc=? WHERE AssetCode=?",
                    "Residual of dissolved Magkota ledger (farm-tokenised, "
                    "fiat withdrawn); component of M1-VAULT-HELD vaulted "
                    "reserve. Origin: " + ORIGIN_REF, now, code)
            print("parented", code, cur.rowcount)

        # 3. annotate per-bank declared rows as detail of M1-VAULT-HELD
        cur.execute(
            "UPDATE sovereign.reserve_assets SET EncumbranceDetails=?, "
            "ModifiedAtUtc=? WHERE AssetCode LIKE 'STAB-%-DECL' AND IsActive=1",
            "declared per-bank allocation; detail under M1-VAULT-HELD",
            now)
        print("decl rows parented:", cur.rowcount)

        # 4. annotate recorded nostro rows as placement evidence
        cur.execute(
            "UPDATE sovereign.reserve_assets SET EncumbranceDetails=?, "
            "ModifiedAtUtc=? WHERE AssetType=13 AND IsActive=1",
            "recorded placement evidence under M1-VAULT-HELD",
            now)
        print("recorded rows annotated:", cur.rowcount)

        # 5. audit-log the normalisation
        ev = sha256_hex(f"NORMALISE|{RUNBOOK}|{corr}")
        cur.execute(
            "INSERT INTO fabric.asset_audit_log "
            "(asset_id, action, actor, actor_role, from_state, to_state, "
            " detail, policy_evaluation, ip_address, correlation_id, "
            " evidence_hash, is_immutable, retention_expires_at, occurred_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            "M1-CANONICAL", "RESERVE-NORMALISATION", "Bryan Maiden", "owner",
            "overlapping-aggregates", "canonical-decomposition",
            "STAB-SPREAD-DECLARED retired; M1 = IN-USE-500T + VAULT-HELD-98.5Q "
            "with component/detail/evidence layers"[:255],
            f"{RUNBOOK}"[:255], "runbook-in-pod", corr, f"sha256:{ev}", 1,
            datetime(2127, 1, 1, tzinfo=timezone.utc), now)
        conn.commit()

        # summary
        cur.execute(
            "SELECT AssetCode, TotalValue, ValuationCurrency, IsActive "
            "FROM sovereign.reserve_assets WHERE IsActive=1 AND "
            "(AssetCode LIKE 'M1-%' OR AssetType IN (10,11,12)) "
            "ORDER BY AssetCode")
        print("CANONICAL:")
        for r in cur.fetchall():
            print(" ", list(r))
    print(f"NORMALISED corr={corr}")


if __name__ == "__main__":
    main()
