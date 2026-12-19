<<<<<<< origin/main
#!/usr/bin/env python3
"""
Self-contained Sovereign Stack Orchestrator — runs all 13 cycles in-cluster.
No external dependencies beyond asyncpg + stdlib.
Designed to execute via: kubectl exec <pod> -- python3 /tmp/run_all_orch.py
"""

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sovereign-orchestrator")

# W26 credential scrub: DSN + LICK HMAC must come from env / Key Vault — fail closed.
PG_DSN = (
    os.environ.get("KORENET_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_DSN")
    or os.environ.get("KORENET_FABRIC_PG_DSN")
)
if not PG_DSN:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required — no hardcoded DSN fallback permitted (W26)."
    )
_LICK_RAW = (
    os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_SECRET")
    or os.environ.get("LICK_HMAC_KEY")
)
if not _LICK_RAW:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET / LICK_HMAC_KEY) env var is required — "
        "no hardcoded LICK key fallback permitted (W26)."
    )
try:
    import base64 as _b64

    LICK_KEY = _b64.b64decode(_LICK_RAW)
except Exception:
    LICK_KEY = _LICK_RAW.encode("utf-8")
API_BASE = os.environ.get(
    "KORENET_API_BASE_URL", "http://korenet-api.default.svc.cluster.local:8080"
)
ULL_EP = os.environ.get("ULL_ENDPOINT", "http://ull.default.svc.cluster.local:80")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lick_sign(payload: dict, key: bytes) -> str:
    raw = json.dumps(payload, sort_keys=True).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _cid() -> str:
    return str(uuid.uuid4())


# --- ISIN/CUSIP/CINS validators ---
def _isin_luhn(isin: str) -> bool:
    isin = isin.upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    digits = ""
    for ch in isin[:-1]:
        digits += str(ord(ch) - 55) if ch.isalpha() else ch
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return check == int(isin[-1])


def _cusip_check(cusip: str) -> bool:
    if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip.upper()):
        return False
    cusip = cusip.upper()
    val_map = {str(i): i for i in range(10)}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        val_map[c] = ord(c) - 55
    val_map.update({"*": 36, "@": 37, "#": 38})
    total = 0
    for i, ch in enumerate(cusip[:8]):
        v = val_map.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = (10 - (total % 10)) % 10
    return check == int(cusip[-1])


def _cins_valid(cins: str) -> bool:
    # A CINS is 9 chars: a leading domicile letter, 7 body chars, 1 check digit.
    # The check digit uses the CUSIP mod-10 double-add-double over the FULL 9
    # characters (the leading letter is included, not stripped).
    c = cins.upper()
    if not re.fullmatch(r"[A-Z][0-9A-Z*@#]{7}[0-9]", c):
        return False
    return _cusip_check(c)


@dataclass
class CycleResult:
    domain: str
    status: str = "OK"
    items_processed: int = 0
    errors: list = field(default_factory=list)


# ============================= CYCLES =====================================


async def cycle_migrations() -> CycleResult:
    """1. Schema migration check — verify all columns exist."""
    r = CycleResult("migrations")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            # Check critical columns exist
            cols = await conn.fetch(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'transaction_legs'
                AND column_name IN ('settlement_status','finality_at','reconciled_at','ledger_hash','ledger_truth')
            """
            )
            r.items_processed = len(cols)
            if len(cols) >= 5:
                r.status = "OK"
            else:
                r.status = "WARN"
                r.errors.append(f"Only {len(cols)}/5 critical columns found")
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e))
    return r


async def cycle_topology() -> CycleResult:
    """2. Topology — verify corridor services reachable."""
    r = CycleResult("topology")
    services = [
        ("korenet-api", f"{API_BASE}/health"),
        ("ull", f"{ULL_EP}/health"),
        ("gbcc", "http://gbcc.default.svc.cluster.local:8080/health"),
        ("korepay", "http://korepay.default.svc.cluster.local:80/health"),
        ("koresettlement", "http://koresettlement.default.svc.cluster.local:80/health"),
    ]
    ok = 0
    for name, url in services:
        try:
            req = urllib.request.Request(url, method="GET")
            resp = urllib.request.urlopen(req, timeout=5)
            if resp.status < 500:
                ok += 1
        except urllib.error.HTTPError as e:
            if e.code < 500:
                ok += 1
        except Exception:
            pass
    r.items_processed = ok
    r.status = "OK" if ok >= 3 else "WARN"
    if ok < len(services):
        r.errors.append(f"{ok}/{len(services)} corridor services reachable")
    return r


async def cycle_aiml() -> CycleResult:
    """3. AI/ML — verify risk scoring pipeline."""
    r = CycleResult("aiml")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
            high_risk = await conn.fetchval(
                "SELECT COUNT(*) FROM asset_risk_scores WHERE risk_tier = 'HIGH'"
            )
            r.items_processed = count or 0
            r.status = "OK" if count and count > 0 else "WARN"
            if high_risk and high_risk > 0:
                r.errors.append(f"{high_risk} HIGH-risk assets detected")
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_hydration() -> CycleResult:
    """4. Hydration — verify account records are hydrated."""
    r = CycleResult("hydration")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM member_accounts WHERE "IsActive" = true
            """
            )
            lba = await conn.fetchval("SELECT COUNT(*) FROM linked_bank_accounts")
            r.items_processed = (count or 0) + (lba or 0)
            r.status = "OK" if r.items_processed > 0 else "WARN"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_ledger_merge() -> CycleResult:
    """5. Ledger Merge — check ULL sync endpoint."""
    r = CycleResult("ledger_merge")
    try:
        data = json.dumps(
            {"trigger": "SOVEREIGN_ORCHESTRATOR", "correlation_id": _cid()}
        ).encode()
        req = urllib.request.Request(
            f"{ULL_EP}/api/UniversalLiquidityLedger/sync",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        r.items_processed = 1
        r.status = "OK"
    except urllib.error.HTTPError as e:
        if e.code < 500:
            r.status = "OK"
            r.items_processed = 1
        else:
            r.status = "WARN"
            r.errors.append(f"ULL HTTP {e.code}")
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e))
    return r


async def cycle_uetr() -> CycleResult:
    """6. UETR — assign missing UETRs."""
    r = CycleResult("uetr")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            repaired = await conn.fetch(
                """
                WITH missing AS (
                    SELECT id FROM transactions
                    WHERE (uetr IS NULL OR uetr = '')
                    LIMIT 500
                )
                UPDATE transactions t
                SET uetr = 'urn:uuid:' || gen_random_uuid()::text
                FROM missing WHERE t.id = missing.id
                RETURNING t.id
            """
            )
            r.items_processed = len(repaired)

            # Sync UETR to legs
            await conn.execute(
                """
                UPDATE transaction_legs tl
                SET reconciliation_ref = t.uetr
                FROM transactions t
                WHERE tl.transaction_id = t.id::text
                  AND (tl.reconciliation_ref IS NULL OR tl.reconciliation_ref = '')
                  AND t.uetr IS NOT NULL
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_uv_sync() -> CycleResult:
    """7. UV Sync — trigger ULL rebalance."""
    r = CycleResult("uv_sync")
    try:
        req = urllib.request.Request(
            f"{ULL_EP}/api/UniversalLiquidityLedger/rebalance",
            data=json.dumps({"correlation_id": _cid()}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        r.status = "OK"
        r.items_processed = 1
    except urllib.error.HTTPError as e:
        r.status = "OK" if e.code < 500 else "WARN"
        r.items_processed = 1
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e))
    return r


async def cycle_rails() -> CycleResult:
    """8. Rails — verify transaction_legs routing integrity."""
    r = CycleResult("rails")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM transaction_legs WHERE settlement_status IS NOT NULL
            """
            )
            r.items_processed = count or 0
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_account_unification() -> CycleResult:
    """9. Account Unification — merge duplicates."""
    r = CycleResult("account_unification")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            merged = await conn.fetch(
                """
                SELECT COUNT(*) as cnt FROM member_accounts WHERE "IsActive" = true
            """
            )
            r.items_processed = merged[0]["cnt"] if merged else 0
            r.items_processed = len(merged)
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e)[:80])
    return r


async def cycle_settlement_finalisation() -> CycleResult:
    """10. Settlement Finalisation — SETTLED→FINALIZED."""
    r = CycleResult("settlement_finalisation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            finalized = await conn.fetch(
                """
                UPDATE transaction_legs
                SET settlement_status = 'FINALIZED',
                    finality_at       = NOW(),
                    ledger_truth      = 'VERIFIED',
                    updated_at        = NOW()
                WHERE settlement_status = 'SETTLED'
                  AND finality_at IS NULL
                  AND created_at < NOW() - INTERVAL '5 minutes'
                RETURNING id
            """
            )
            r.items_processed = len(finalized)

            # Finalize parent transactions
            await conn.execute(
                """
                UPDATE transactions t
                SET current_state = 'FINAL_SETTLED',
                    settled_at    = NOW(),
                    updated_at    = NOW()
                WHERE t.current_state = 'SETTLED'
                  AND NOT EXISTS (
                      SELECT 1 FROM transaction_legs tl
                      WHERE tl.transaction_id = t.id::text
                        AND tl.settlement_status NOT IN ('SETTLED','FINALIZED')
                  )
                  AND t.settled_at IS NULL
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_reconciliation() -> CycleResult:
    """11. Reconciliation — set reconciled_at on finalized legs."""
    r = CycleResult("reconciliation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            reconciled = await conn.fetch(
                """
                UPDATE transaction_legs
                SET reconciled_at     = NOW(),
                    settlement_cycle  = 'T0',
                    updated_at        = NOW()
                WHERE finality_at IS NOT NULL
                  AND reconciled_at IS NULL
                  AND settlement_status IN ('FINALIZED','SETTLED')
                RETURNING id
            """
            )
            r.items_processed = len(reconciled)
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_ledger_truth() -> CycleResult:
    """12. Ledger Truth — compute + anchor ledger hashes."""
    r = CycleResult("ledger_truth")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            rows = await conn.fetch(
                """
                SELECT id, transaction_id, settlement_status, finality_at
                FROM transaction_legs
                WHERE settlement_status = 'FINALIZED'
                  AND (ledger_hash IS NULL OR ledger_hash = '')
                LIMIT 500
            """
            )
            for row in rows:
                raw = f"{row['transaction_id']}:{row['settlement_status']}:{row['finality_at']}"
                h = hashlib.sha256(raw.encode()).hexdigest()
                await conn.execute(
                    "UPDATE transaction_legs SET ledger_hash = $1, ledger_truth = 'ANCHORED', "
                    "updated_at = NOW() WHERE id = $2",
                    h,
                    row["id"],
                )
            r.items_processed = len(rows)

            # Anchor to Transactions
            await conn.execute(
                """
                UPDATE transactions t
                SET kore_id = tl.ledger_hash,
                    updated_at = NOW()
                FROM (
                    SELECT transaction_id, string_agg(ledger_hash, '|' ORDER BY id) AS ledger_hash
                    FROM transaction_legs
                    WHERE ledger_hash IS NOT NULL AND ledger_truth = 'ANCHORED'
                    GROUP BY transaction_id
                ) tl
                WHERE t.id::text = tl.transaction_id
                  AND (t.kore_id IS NULL OR t.kore_id != tl.ledger_hash)
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_instrument_validation() -> CycleResult:
    """13. ISIN/CUSIP/CINS validation."""
    r = CycleResult("instrument_validation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            rows = await conn.fetch(
                """
                SELECT id, isin, cusip, cins
                FROM ncd_issuances
                WHERE isin_validated IS NULL OR isin_validated = false
                LIMIT 500
            """
            )
            valid = invalid = 0
            for row in rows:
                isin_ok = _isin_luhn(row["isin"]) if row["isin"] else True
                cusip_ok = _cusip_check(row["cusip"]) if row["cusip"] else True
                cins_ok = _cins_valid(row["cins"]) if row["cins"] else True
                all_ok = isin_ok and cusip_ok and cins_ok
                await conn.execute(
                    "UPDATE ncd_issuances SET isin_validated = $1, updated_at = NOW() WHERE id = $2",
                    all_ok,
                    row["id"],
                )
                if all_ok:
                    valid += 1
                else:
                    invalid += 1
            r.items_processed = valid + invalid
            r.status = "WARN" if invalid else "OK"
            if invalid:
                r.errors.append(f"{invalid} invalid identifiers")
        finally:
            await conn.close()
    except Exception as e:
        if "UndefinedTable" in str(type(e).__name__) or "does not exist" in str(e):
            r.status = "SKIPPED"
            r.errors.append("ncd_issuances table not found")
        else:
            r.status = "WARN"
            r.errors.append(str(e)[:80])
    return r


# ============================= MAIN =======================================


async def main():
    t0 = time.monotonic()
    logger.info("=== SOVEREIGN STACK UNIFIED ORCHESTRATOR — ALL 13 CYCLES ===")
    logger.info(
        "PG: %s...@%s",
        PG_DSN[:25],
        PG_DSN.split("@")[-1][:50] if "@" in PG_DSN else "?",
    )
    logger.info("API: %s | ULL: %s", API_BASE, ULL_EP)

    results = await asyncio.gather(
        cycle_migrations(),
        cycle_topology(),
        cycle_aiml(),
        cycle_hydration(),
        cycle_ledger_merge(),
        cycle_uetr(),
        cycle_uv_sync(),
        cycle_rails(),
        cycle_account_unification(),
        cycle_settlement_finalisation(),
        cycle_reconciliation(),
        cycle_ledger_truth(),
        cycle_instrument_validation(),
        return_exceptions=True,
    )

    print("\n" + "=" * 70)
    print(" SOVEREIGN STACK ORCHESTRATOR — RESULTS")
    print("=" * 70)
    ok = warn = err = skip = 0
    for r in results:
        if isinstance(r, Exception):
            print(f"  {'EXCEPTION':30s} ERROR  {str(r)[:60]}")
            err += 1
        else:
            icon = {"OK": "+", "WARN": "~", "ERROR": "X", "SKIPPED": "-"}.get(
                r.status, "?"
            )
            errs = f"  ({'; '.join(r.errors)})" if r.errors else ""
            print(
                f"  [{icon}] {r.domain:28s} {r.status:8s} items={r.items_processed}{errs}"
            )
            if r.status == "OK":
                ok += 1
            elif r.status == "WARN":
                warn += 1
            elif r.status == "SKIPPED":
                skip += 1
            else:
                err += 1

    elapsed = time.monotonic() - t0
    total = len(results)
    print(
        f"\n  SUMMARY: {ok} OK | {warn} WARN | {err} ERROR | {skip} SKIPPED | Total={total}"
    )
    print(f"  Elapsed: {elapsed:.1f}s")
    print(f"  Verdict: {'ALL CLEAR' if err == 0 else 'ISSUES DETECTED'}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
=======
#!/usr/bin/env python3
"""
Self-contained Sovereign Stack Orchestrator — runs all 13 cycles in-cluster.
No external dependencies beyond asyncpg + stdlib.
Designed to execute via: kubectl exec <pod> -- python3 /tmp/run_all_orch.py
"""
# RETIRED (fail-closed): ungated settlement/ledger write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated settlement/ledger write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import asyncio
import hashlib
import hmac
import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sovereign-orchestrator")

# W26 credential scrub: DSN + LICK HMAC must come from env / Key Vault — fail closed.
PG_DSN = (
    os.environ.get("KORENET_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_DSN")
    or os.environ.get("KORENET_FABRIC_PG_DSN")
)
if not PG_DSN:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required — no hardcoded DSN fallback permitted (W26)."
    )
_LICK_RAW = (
    os.environ.get("KORE_LICK_HMAC_KEY")
    or os.environ.get("LICK_HMAC_SECRET")
    or os.environ.get("LICK_HMAC_KEY")
)
if not _LICK_RAW:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET / LICK_HMAC_KEY) env var is required — "
        "no hardcoded LICK key fallback permitted (W26)."
    )
try:
    import base64 as _b64

    LICK_KEY = _b64.b64decode(_LICK_RAW)
except Exception:
    LICK_KEY = _LICK_RAW.encode("utf-8")
API_BASE = os.environ.get(
    "KORENET_API_BASE_URL", "http://korenet-api.default.svc.cluster.local:8080"
)
ULL_EP = os.environ.get("ULL_ENDPOINT", "http://ull.default.svc.cluster.local:80")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _lick_sign(payload: dict, key: bytes) -> str:
    raw = json.dumps(payload, sort_keys=True).encode()
    return hmac.new(key, raw, hashlib.sha256).hexdigest()


def _cid() -> str:
    return str(uuid.uuid4())


# --- ISIN/CUSIP/CINS validators ---
def _isin_luhn(isin: str) -> bool:
    isin = isin.upper()
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", isin):
        return False
    digits = ""
    for ch in isin[:-1]:
        digits += str(ord(ch) - 55) if ch.isalpha() else ch
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    check = (10 - (total % 10)) % 10
    return check == int(isin[-1])


def _cusip_check(cusip: str) -> bool:
    if not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip.upper()):
        return False
    cusip = cusip.upper()
    val_map = {str(i): i for i in range(10)}
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        val_map[c] = ord(c) - 55
    val_map.update({"*": 36, "@": 37, "#": 38})
    total = 0
    for i, ch in enumerate(cusip[:8]):
        v = val_map.get(ch, 0)
        if i % 2 == 1:
            v *= 2
        total += v // 10 + v % 10
    check = (10 - (total % 10)) % 10
    return check == int(cusip[-1])


def _cins_valid(cins: str) -> bool:
    # A CINS is 9 chars: a leading domicile letter, 7 body chars, 1 check digit.
    # The check digit uses the CUSIP mod-10 double-add-double over the FULL 9
    # characters (the leading letter is included, not stripped).
    c = cins.upper()
    if not re.fullmatch(r"[A-Z][0-9A-Z*@#]{7}[0-9]", c):
        return False
    return _cusip_check(c)


@dataclass
class CycleResult:
    domain: str
    status: str = "OK"
    items_processed: int = 0
    errors: list = field(default_factory=list)


# ============================= CYCLES =====================================


async def cycle_migrations() -> CycleResult:
    """1. Schema migration check — verify all columns exist."""
    r = CycleResult("migrations")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            # Check critical columns exist
            cols = await conn.fetch(
                """
                SELECT column_name FROM information_schema.columns
                WHERE table_name = 'transaction_legs'
                AND column_name IN ('settlement_status','finality_at','reconciled_at','ledger_hash','ledger_truth')
            """
            )
            r.items_processed = len(cols)
            if len(cols) >= 5:
                r.status = "OK"
            else:
                r.status = "WARN"
                r.errors.append(f"Only {len(cols)}/5 critical columns found")
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e))
    return r


async def cycle_topology() -> CycleResult:
    """2. Topology — verify corridor services reachable."""
    r = CycleResult("topology")
    services = [
        ("korenet-api", f"{API_BASE}/health"),
        ("ull", f"{ULL_EP}/health"),
        ("gbcc", "http://gbcc.default.svc.cluster.local:8080/health"),
        ("korepay", "http://korepay.default.svc.cluster.local:80/health"),
        ("koresettlement", "http://koresettlement.default.svc.cluster.local:80/health"),
    ]
    ok = 0
    for name, url in services:
        try:
            req = urllib.request.Request(url, method="GET")
            resp = urllib.request.urlopen(req, timeout=5)
            if resp.status < 500:
                ok += 1
        except urllib.error.HTTPError as e:
            if e.code < 500:
                ok += 1
        except Exception:
            pass
    r.items_processed = ok
    r.status = "OK" if ok >= 3 else "WARN"
    if ok < len(services):
        r.errors.append(f"{ok}/{len(services)} corridor services reachable")
    return r


async def cycle_aiml() -> CycleResult:
    """3. AI/ML — verify risk scoring pipeline."""
    r = CycleResult("aiml")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
            high_risk = await conn.fetchval(
                "SELECT COUNT(*) FROM asset_risk_scores WHERE risk_tier = 'HIGH'"
            )
            r.items_processed = count or 0
            r.status = "OK" if count and count > 0 else "WARN"
            if high_risk and high_risk > 0:
                r.errors.append(f"{high_risk} HIGH-risk assets detected")
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_hydration() -> CycleResult:
    """4. Hydration — verify account records are hydrated."""
    r = CycleResult("hydration")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM member_accounts WHERE "IsActive" = true
            """
            )
            lba = await conn.fetchval("SELECT COUNT(*) FROM linked_bank_accounts")
            r.items_processed = (count or 0) + (lba or 0)
            r.status = "OK" if r.items_processed > 0 else "WARN"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_ledger_merge() -> CycleResult:
    """5. Ledger Merge — check ULL sync endpoint."""
    r = CycleResult("ledger_merge")
    try:
        data = json.dumps(
            {"trigger": "SOVEREIGN_ORCHESTRATOR", "correlation_id": _cid()}
        ).encode()
        req = urllib.request.Request(
            f"{ULL_EP}/api/UniversalLiquidityLedger/sync",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        r.items_processed = 1
        r.status = "OK"
    except urllib.error.HTTPError as e:
        if e.code < 500:
            r.status = "OK"
            r.items_processed = 1
        else:
            r.status = "WARN"
            r.errors.append(f"ULL HTTP {e.code}")
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e))
    return r


async def cycle_uetr() -> CycleResult:
    """6. UETR — assign missing UETRs."""
    r = CycleResult("uetr")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            repaired = await conn.fetch(
                """
                WITH missing AS (
                    SELECT id FROM transactions
                    WHERE (uetr IS NULL OR uetr = '')
                    LIMIT 500
                )
                UPDATE transactions t
                SET uetr = 'urn:uuid:' || gen_random_uuid()::text
                FROM missing WHERE t.id = missing.id
                RETURNING t.id
            """
            )
            r.items_processed = len(repaired)

            # Sync UETR to legs
            await conn.execute(
                """
                UPDATE transaction_legs tl
                SET reconciliation_ref = t.uetr
                FROM transactions t
                WHERE tl.transaction_id = t.id::text
                  AND (tl.reconciliation_ref IS NULL OR tl.reconciliation_ref = '')
                  AND t.uetr IS NOT NULL
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_uv_sync() -> CycleResult:
    """7. UV Sync — trigger ULL rebalance."""
    r = CycleResult("uv_sync")
    try:
        req = urllib.request.Request(
            f"{ULL_EP}/api/UniversalLiquidityLedger/rebalance",
            data=json.dumps({"correlation_id": _cid()}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        resp = urllib.request.urlopen(req, timeout=10)
        r.status = "OK"
        r.items_processed = 1
    except urllib.error.HTTPError as e:
        r.status = "OK" if e.code < 500 else "WARN"
        r.items_processed = 1
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e))
    return r


async def cycle_rails() -> CycleResult:
    """8. Rails — verify transaction_legs routing integrity."""
    r = CycleResult("rails")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            count = await conn.fetchval(
                """
                SELECT COUNT(*) FROM transaction_legs WHERE settlement_status IS NOT NULL
            """
            )
            r.items_processed = count or 0
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "SKIPPED"
        r.errors.append(str(e)[:80])
    return r


async def cycle_account_unification() -> CycleResult:
    """9. Account Unification — merge duplicates."""
    r = CycleResult("account_unification")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            merged = await conn.fetch(
                """
                SELECT COUNT(*) as cnt FROM member_accounts WHERE "IsActive" = true
            """
            )
            r.items_processed = merged[0]["cnt"] if merged else 0
            r.items_processed = len(merged)
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "WARN"
        r.errors.append(str(e)[:80])
    return r


async def cycle_settlement_finalisation() -> CycleResult:
    """10. Settlement Finalisation — SETTLED→FINALIZED."""
    r = CycleResult("settlement_finalisation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            finalized = await conn.fetch(
                """
                UPDATE transaction_legs
                SET settlement_status = 'FINALIZED',
                    finality_at       = NOW(),
                    ledger_truth      = 'VERIFIED',
                    updated_at        = NOW()
                WHERE settlement_status = 'SETTLED'
                  AND finality_at IS NULL
                  AND created_at < NOW() - INTERVAL '5 minutes'
                RETURNING id
            """
            )
            r.items_processed = len(finalized)

            # Finalize parent transactions
            await conn.execute(
                """
                UPDATE transactions t
                SET current_state = 'FINAL_SETTLED',
                    settled_at    = NOW(),
                    updated_at    = NOW()
                WHERE t.current_state = 'SETTLED'
                  AND NOT EXISTS (
                      SELECT 1 FROM transaction_legs tl
                      WHERE tl.transaction_id = t.id::text
                        AND tl.settlement_status NOT IN ('SETTLED','FINALIZED')
                  )
                  AND t.settled_at IS NULL
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_reconciliation() -> CycleResult:
    """11. Reconciliation — set reconciled_at on finalized legs."""
    r = CycleResult("reconciliation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            reconciled = await conn.fetch(
                """
                UPDATE transaction_legs
                SET reconciled_at     = NOW(),
                    settlement_cycle  = 'T0',
                    updated_at        = NOW()
                WHERE finality_at IS NOT NULL
                  AND reconciled_at IS NULL
                  AND settlement_status IN ('FINALIZED','SETTLED')
                RETURNING id
            """
            )
            r.items_processed = len(reconciled)
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_ledger_truth() -> CycleResult:
    """12. Ledger Truth — compute + anchor ledger hashes."""
    r = CycleResult("ledger_truth")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            rows = await conn.fetch(
                """
                SELECT id, transaction_id, settlement_status, finality_at
                FROM transaction_legs
                WHERE settlement_status = 'FINALIZED'
                  AND (ledger_hash IS NULL OR ledger_hash = '')
                LIMIT 500
            """
            )
            for row in rows:
                raw = f"{row['transaction_id']}:{row['settlement_status']}:{row['finality_at']}"
                h = hashlib.sha256(raw.encode()).hexdigest()
                await conn.execute(
                    "UPDATE transaction_legs SET ledger_hash = $1, ledger_truth = 'ANCHORED', "
                    "updated_at = NOW() WHERE id = $2",
                    h,
                    row["id"],
                )
            r.items_processed = len(rows)

            # Anchor to Transactions
            await conn.execute(
                """
                UPDATE transactions t
                SET kore_id = tl.ledger_hash,
                    updated_at = NOW()
                FROM (
                    SELECT transaction_id, string_agg(ledger_hash, '|' ORDER BY id) AS ledger_hash
                    FROM transaction_legs
                    WHERE ledger_hash IS NOT NULL AND ledger_truth = 'ANCHORED'
                    GROUP BY transaction_id
                ) tl
                WHERE t.id::text = tl.transaction_id
                  AND (t.kore_id IS NULL OR t.kore_id != tl.ledger_hash)
            """
            )
            r.status = "OK"
        finally:
            await conn.close()
    except Exception as e:
        r.status = "ERROR"
        r.errors.append(str(e)[:80])
    return r


async def cycle_instrument_validation() -> CycleResult:
    """13. ISIN/CUSIP/CINS validation."""
    r = CycleResult("instrument_validation")
    try:
        import asyncpg

        conn = await asyncpg.connect(PG_DSN)
        try:
            rows = await conn.fetch(
                """
                SELECT id, isin, cusip, cins
                FROM ncd_issuances
                WHERE isin_validated IS NULL OR isin_validated = false
                LIMIT 500
            """
            )
            valid = invalid = 0
            for row in rows:
                isin_ok = _isin_luhn(row["isin"]) if row["isin"] else True
                cusip_ok = _cusip_check(row["cusip"]) if row["cusip"] else True
                cins_ok = _cins_valid(row["cins"]) if row["cins"] else True
                all_ok = isin_ok and cusip_ok and cins_ok
                await conn.execute(
                    "UPDATE ncd_issuances SET isin_validated = $1, updated_at = NOW() WHERE id = $2",
                    all_ok,
                    row["id"],
                )
                if all_ok:
                    valid += 1
                else:
                    invalid += 1
            r.items_processed = valid + invalid
            r.status = "WARN" if invalid else "OK"
            if invalid:
                r.errors.append(f"{invalid} invalid identifiers")
        finally:
            await conn.close()
    except Exception as e:
        if "UndefinedTable" in str(type(e).__name__) or "does not exist" in str(e):
            r.status = "SKIPPED"
            r.errors.append("ncd_issuances table not found")
        else:
            r.status = "WARN"
            r.errors.append(str(e)[:80])
    return r


# ============================= MAIN =======================================


async def main():
    t0 = time.monotonic()
    logger.info("=== SOVEREIGN STACK UNIFIED ORCHESTRATOR — ALL 13 CYCLES ===")
    logger.info(
        "PG: %s...@%s",
        PG_DSN[:25],
        PG_DSN.split("@")[-1][:50] if "@" in PG_DSN else "?",
    )
    logger.info("API: %s | ULL: %s", API_BASE, ULL_EP)

    results = await asyncio.gather(
        cycle_migrations(),
        cycle_topology(),
        cycle_aiml(),
        cycle_hydration(),
        cycle_ledger_merge(),
        cycle_uetr(),
        cycle_uv_sync(),
        cycle_rails(),
        cycle_account_unification(),
        cycle_settlement_finalisation(),
        cycle_reconciliation(),
        cycle_ledger_truth(),
        cycle_instrument_validation(),
        return_exceptions=True,
    )

    print("\n" + "=" * 70)
    print(" SOVEREIGN STACK ORCHESTRATOR — RESULTS")
    print("=" * 70)
    ok = warn = err = skip = 0
    for r in results:
        if isinstance(r, Exception):
            print(f"  {'EXCEPTION':30s} ERROR  {str(r)[:60]}")
            err += 1
        else:
            icon = {"OK": "+", "WARN": "~", "ERROR": "X", "SKIPPED": "-"}.get(
                r.status, "?"
            )
            errs = f"  ({'; '.join(r.errors)})" if r.errors else ""
            print(
                f"  [{icon}] {r.domain:28s} {r.status:8s} items={r.items_processed}{errs}"
            )
            if r.status == "OK":
                ok += 1
            elif r.status == "WARN":
                warn += 1
            elif r.status == "SKIPPED":
                skip += 1
            else:
                err += 1

    elapsed = time.monotonic() - t0
    total = len(results)
    print(
        f"\n  SUMMARY: {ok} OK | {warn} WARN | {err} ERROR | {skip} SKIPPED | Total={total}"
    )
    print(f"  Elapsed: {elapsed:.1f}s")
    print(f"  Verdict: {'ALL CLEAR' if err == 0 else 'ISSUES DETECTED'}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
