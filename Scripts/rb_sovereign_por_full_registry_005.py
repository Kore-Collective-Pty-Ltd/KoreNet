"""RB-SOVEREIGN-POR-005 — full bank registry wiring + corrected composition.

Owner corrections (2026-10-16):
  - Bank universe is the registered institution set
    (fabric.fabric_institution_topologies, 50 institutions), not only the
    38 with active nostro positions.
  - M1 disposition: ~500T in use, the rest held in vaults (spread across
    the correspondent banks).

Actions:
  1. Add STAB-{BIC}-DECL declared 250B rows for every registered
     institution not yet wired (currency derived from BIC country).
  2. Record M1 disposition rows: M1-IN-USE-500T (500T declared in
     circulation use, incl. the 8.5Q burn allocation) and
     M1-VAULT-HELD (98.5Q declared vaulted reserve).
  3. Immutable link-evidence rows to the Wells Fargo origin for each
     newly wired bank.

Non-destructive; inserts only; idempotent.
"""

import hashlib
import hmac
import os
import sys
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/app")
import korenet_infrastructure.persistence.sql_database as m  # noqa: E402

RUNBOOK = "RB-SOVEREIGN-POR-005"
DECLARED_PER_BANK = 250_000_000_000
IN_USE = 500_000_000_000_000        # 500T in use
DECLARED_M1 = 99_000_000_000_000_000
VAULT_HELD = DECLARED_M1 - IN_USE   # 98.5Q vaulted
WF_SWIFT, WF_ACCT = "WFBIUS6S", "WF-OPS-USD-001"
WF_VAULT = "WELLS-FARGO-SOVEREIGN-PERPETUAL-20251203"
ORIGIN_REF = f"{WF_SWIFT}/{WF_ACCT} via {WF_VAULT}"
RESERVE_ID = str(uuid.uuid5(uuid.NAMESPACE_URL,
                            "korenet://sovereign/reserve/primary"))
BIC_CCY = {"US": "USD", "AU": "AUD", "CN": "CNY", "JP": "JPY", "ZA": "ZAR",
           "AE": "AED", "NL": "EUR", "CA": "CAD", "PH": "PHP", "GB": "GBP",
           "CH": "CHF", "DE": "EUR", "FR": "EUR", "HK": "HKD", "SG": "SGD",
           "KE": "KES", "GH": "GHS", "NG": "NGN", "MM": "PHP", "LI": "CHF",
           "SZ": "ZAR", "NZ": "NZD", "SE": "SEK", "NO": "NOK", "DK": "DKK"}


def sha256_hex(s):
    return hashlib.sha256(s.encode()).hexdigest()


def lick_sign(payload):
    key = (os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_KEY")
           or os.environ.get("UNIVERSAL_LICK_HMAC_KEY")
           or os.environ.get("KORENET_SIGNING_KEY") or "")
    if not key:
        raise RuntimeError("no LICK HMAC key")
    return hmac.new(key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def add_link(cur, code, bank, ccy, amount, corr, now):
    ev = sha256_hex(f"{code}|{ORIGIN_REF}|{corr}")
    cur.execute(
        "INSERT INTO fabric.asset_audit_log "
        "(asset_id, action, actor, actor_role, from_state, to_state, "
        " detail, policy_evaluation, ip_address, correlation_id, "
        " evidence_hash, is_immutable, retention_expires_at, occurred_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        code, "RESERVE-ORIGIN-LINK", "Bryan Maiden", "owner",
        f"origin:{WF_SWIFT}", "declared-stabilisation",
        f"{bank} declared 250B {ccy} linked to Wells origin {WF_ACCT}"[:255],
        f"{RUNBOOK}; registered institution"[:255], "runbook-in-pod",
        corr, f"sha256:{ev}", 1,
        datetime(2126, 1, 1, tzinfo=timezone.utc), now)


def add_asset(cur, code, name, atype, val, ccy, cust_id, cust_name, acct_ref,
              location, juris, vsrc, enc, enc_det, desc, now):
    ah = sha256_hex(f"{code}|{val}|{ccy}|{cust_name}|{ORIGIN_REF}")
    cur.execute(
        "INSERT INTO sovereign.reserve_assets "
        "(Id, ReserveId, AssetCode, AssetName, AssetType, Description, "
        " Quantity, Unit, UnitValue, TotalValue, ValuationCurrency, "
        " BlockchainAddress, BlockchainNetwork, CustodianId, CustodianName, "
        " CustodianAccountReference, Location, Jurisdiction, AcquiredAtUtc, "
        " AcquisitionCost, AcquisitionCurrency, LastValuationUtc, "
        " ValuationSource, IsEncumbered, EncumbranceDetails, IsActive, "
        " AssetHash, LickSignature, CreatedAtUtc, ModifiedAtUtc) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        str(uuid.uuid4()), RESERVE_ID, code, name, atype, desc,
        val, ccy, 1.0, val, ccy, f"korevault:{WF_VAULT}", "KORECHAIN",
        cust_id, cust_name, acct_ref, location, juris, now, val, ccy, now,
        vsrc, enc, enc_det, 1, f"sha256:{ah}", lick_sign(ah), now, now)


def main():
    now = datetime.now(timezone.utc)
    corr = str(uuid.uuid4())
    db = m.get_database(m.DB_FABRIC)
    NOSTRO_SWIFT = {"WISE": "TRWIGB2L", "BIDVEST": "BIDBZAJJ", "US_BANK": None}

    with db._connect() as conn:
        cur = conn.cursor()
        cur.execute("SELECT institution_key, display_name, bic "
                    "FROM fabric.fabric_institution_topologies")
        insts = cur.fetchall()
        cur.execute("SELECT AssetCode FROM sovereign.reserve_assets "
                    "WHERE AssetCode LIKE 'STAB-%-DECL'")
        have = {r[0][5:-5] for r in cur.fetchall()}

        written = 0
        for key, name, bic in insts:
            bic_eff = bic or NOSTRO_SWIFT.get(key) or f"UNREG-{key}"
            if bic_eff in have:
                continue
            ccy = BIC_CCY.get((bic or "  US  ")[4:6].upper(), "USD") \
                if bic else ("GBP" if key == "WISE" else
                             "ZAR" if key == "BIDVEST" else "USD")
            code = f"STAB-{bic_eff}-DECL"
            cur.execute("SELECT COUNT(*) FROM sovereign.reserve_assets "
                        "WHERE AssetCode=?", code)
            if cur.fetchone()[0]:
                continue
            desc = (f"Declared stabilisation allocation ~250B {ccy} at "
                    f"{name} ({bic_eff}) — registered institution; "
                    f"strengthens counterparty bank. Origin: {ORIGIN_REF}")
            add_asset(cur, code, f"{name} declared stabilisation ({ccy})",
                      15, DECLARED_PER_BANK, ccy, bic_eff, name,
                      f"origin:{ORIGIN_REF}", f"{name} correspondent",
                      "GLOBAL", "OWNER-DECLARED", 1,
                      "declared bank stabilisation ~250B per bank", desc, now)
            add_link(cur, code, name, ccy, DECLARED_PER_BANK, corr, now)
            written += 1

        # corrected M1 disposition rows
        for code, name, val, enc, encdet, desc in [
            ("M1-IN-USE-500T", "M1 in circulation use (declared 500T)",
             IN_USE, 1,
             "in circulation use; includes 8.5Q burn allocation",
             "Declared M1 in use: 500T ZAR. Owner states the rest is held "
             "in vaults across correspondent banks. Origin: " + ORIGIN_REF),
            ("M1-VAULT-HELD", "M1 vaulted reserve remainder (declared 98.5Q)",
             VAULT_HELD, 0, None,
             "Declared M1 remainder held in vaults, spread across the "
             "correspondent bank network. Origin: " + ORIGIN_REF)]:
            cur.execute("SELECT COUNT(*) FROM sovereign.reserve_assets "
                        "WHERE AssetCode=?", code)
            if cur.fetchone()[0]:
                continue
            add_asset(cur, code, name, 16, val, "ZAR", "KORE-SOV",
                      "KoreNet Sovereign Treasury", ORIGIN_REF,
                      "Sovereign vault network", "GLOBAL", "OWNER-DECLARED",
                      enc, encdet, desc, now)
            written += 1

        conn.commit()
    print(f"REGISTRY-WIRED institutions={len(insts)} new={written} "
          f"inUse={IN_USE} vaultHeld={VAULT_HELD} corr={corr}")


if __name__ == "__main__":
    main()
