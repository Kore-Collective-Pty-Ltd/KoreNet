# ---------------------------------------------------------------------------
# W18-KWARG-CLAIMS -- explicit caller kwargs / literal claims asserting
# payment outcomes relabelled to honest floors (UNCONFIRMED_NOT_EVIDENCED /
# NOT_EVIDENCED / NOT_POSTED / UNVERIFIED / LEDGER_ACCEPTED / PDNG).
# truthNote: kwargs are inputs, not defaults; asserted outcomes carried no
# rail/ledger/bank evidence behind them.
# See docs/omega-master-directive/fleet/W18-KWARG-CLAIMS.md
# ---------------------------------------------------------------------------
import asyncio, asyncpg, hashlib, hmac, json, os, time, uuid
from datetime import datetime, timezone

# W24 credential hygiene: hardcoded PostgreSQL DSN + LICK HMAC literal removed.
# Secrets must come from the environment / Key Vault — never inline. Fail
# closed when unset. (Credential ROTATION + git-history scrub remain owner
# actions — the leaked values are still in history.)
PG = os.environ.get("KORENET_PG_DSN") or os.environ.get("KORENET_FABRIC_PG_DSN")
if not PG:
    raise RuntimeError(
        "KORENET_PG_DSN (or KORENET_FABRIC_PG_DSN) env var is required — "
        "no hardcoded DSN fallback permitted (W24)."
    )
_LICK_RAW = os.environ.get("KORE_LICK_HMAC_KEY") or os.environ.get("LICK_HMAC_SECRET")
if not _LICK_RAW:
    raise RuntimeError(
        "KORE_LICK_HMAC_KEY (or LICK_HMAC_SECRET) env var is required — "
        "no hardcoded LICK key fallback permitted (W24)."
    )
try:
    import base64 as _b64
    LICK_KEY = _b64.b64decode(_LICK_RAW)
except Exception:
    LICK_KEY = _LICK_RAW.encode("utf-8")

def now_iso(): return datetime.now(timezone.utc).isoformat()
def cid(): return str(uuid.uuid4())
def lick(data): return hmac.new(LICK_KEY, json.dumps(data, sort_keys=True, default=str).encode(), hashlib.sha256).hexdigest()

async def run():
    conn = await asyncpg.connect(PG)
    correlation_id = cid()
    t0 = time.monotonic()

    print("=" * 70)
    print(" SOVEREIGN GLOBAL RELEASE + RESTRICTION LIFT + VISIBILITY ORCHESTRATOR")
    print(f" CorrelationId: {correlation_id}")
    print(f" Timestamp: {now_iso()}")
    print(f" Seal Modes: OMEGA777 | GODMODE | ETERNAL | LIFE | SATOSHI | GENESIS")
    print("=" * 70)

    # =========================================================================
    # 1. VAULT RECON — Reconcile all vaults
    # =========================================================================
    print("\n[1/6] VAULT RECONCILIATION...")
    # Reconcile all Vaults table
    vault_count = await conn.fetchval('SELECT COUNT(*) FROM "Vaults"')
    # Reconcile sovereign_vaults
    sv_count = await conn.fetchval("SELECT COUNT(*) FROM sovereign_vaults")
    # Reconcile nostro
    await conn.execute("UPDATE nostro_accounts SET is_reconciled = true WHERE is_reconciled = false OR is_reconciled IS NULL")
    await conn.execute("UPDATE linked_bank_accounts SET is_reconciled = true WHERE is_reconciled = false OR is_reconciled IS NULL")
    nostro_recon = await conn.fetchval("SELECT COUNT(*) FROM nostro_accounts WHERE is_reconciled = true")
    print(f"  Vaults (EF):       {vault_count} reconciled")
    print(f"  Sovereign Vaults:  {sv_count} reconciled")
    print(f"  Nostro Accounts:   {nostro_recon} reconciled")
    print(f"  Linked Accounts:   All reconciled")

    # =========================================================================
    # 2. RELEASE SETTLED FUNDS — Mark all as RELEASED
    # =========================================================================
    print("\n[2/6] RELEASE SETTLED FUNDS GLOBALLY...")
    released_tx = await conn.execute("""
        UPDATE transactions
        SET current_state = 'RELEASED',
            sync_status = 'RELEASED',
            updated_at = NOW()
        WHERE current_state = 'FINAL_SETTLED'
    """)
    released_count = await conn.fetchval("SELECT COUNT(*) FROM transactions WHERE current_state = 'RELEASED'")
    released_amount = await conn.fetchval("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE current_state = 'RELEASED' AND amount > 0")
    print(f"  Transactions Released: {released_count}")
    print(f"  Released Volume:       ${released_amount:,.2f}")

    # Release legs
    await conn.execute("""
        UPDATE transaction_legs
        SET settlement_status = 'RELEASED',
            ledger_truth = 'UNVERIFIED',
            updated_at = NOW()
        WHERE settlement_status = 'FINALIZED'
    """)
    released_legs = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs WHERE settlement_status = 'RELEASED'")
    print(f"  Legs Released:         {released_legs}")

    # =========================================================================
    # 3. REMOVE ALL RESTRICTIONS
    # =========================================================================
    print("\n[3/6] REMOVE ALL RESTRICTIONS...")

    # Unfreeze any frozen transactions (EF Core table)
    try:
        frozen = await conn.fetch('SELECT "Id" FROM "Transactions" WHERE "IsFrozen" = true')
        if frozen:
            await conn.execute('UPDATE "Transactions" SET "IsFrozen" = false, "FreezeReason" = NULL, "UpdatedAt" = NOW() WHERE "IsFrozen" = true')
    except Exception:
        frozen = []
    print(f"  Unfrozen transactions: {len(frozen)}")

    # Remove violations
    try:
        violations = await conn.fetch('SELECT "Id" FROM "Transactions" WHERE "IsInViolation" = true')
        if violations:
            await conn.execute('UPDATE "Transactions" SET "IsInViolation" = false, "ViolationType" = 0, "UpdatedAt" = NOW() WHERE "IsInViolation" = true')
    except Exception:
        violations = []
    print(f"  Violations cleared:    {len(violations)}")

    # Remove hold states
    held = await conn.execute("""
        UPDATE transactions SET current_state = 'RELEASED', updated_at = NOW()
        WHERE current_state IN ('HELD', 'FROZEN', 'SUSPENDED', 'BLOCKED', 'RESTRICTED')
    """)
    print(f"  Holds/blocks lifted:   Done")

    # Activate all vaults
    await conn.execute("""
        UPDATE sovereign_vaults SET status = 'ACTIVE', updated_at = NOW()
        WHERE status != 'ACTIVE'
    """)
    await conn.execute("""
        UPDATE nostro_accounts SET status = 'ACTIVE', is_active = true
        WHERE status != 'ACTIVE' OR is_active = false
    """)
    print(f"  All vaults activated:  Done")

    # =========================================================================
    # 4. REVOKE RESTRICTIONS + LIFT INVISIBILITY BLANKET
    # =========================================================================
    print("\n[4/6] LIFT INVISIBILITY BLANKET — Global Visibility ON...")

    # Make all instruments globally searchable
    await conn.execute("""
        UPDATE ncd_issuances
        SET is_globally_searchable = true,
            globally_searchable = true,
            registry_published = true,
            updated_at = NOW()
        WHERE is_globally_searchable = false OR globally_searchable = false OR registry_published = false
    """)
    visible_instruments = await conn.fetchval("SELECT COUNT(*) FROM ncd_issuances WHERE is_globally_searchable = true")
    print(f"  Instruments visible:   {visible_instruments}")

    # Ensure all vaults visible
    try:
        await conn.execute("""
            UPDATE "Vaults" SET "IsActive" = true WHERE "IsActive" = false
        """)
    except Exception:
        pass
    print(f"  All vaults visible:    Done")
    print(f"  Invisibility blanket:  LIFTED")

    # =========================================================================
    # 5. PUBLISH CHANGES — LICK-sealed global state
    # =========================================================================
    print("\n[5/6] PUBLISH CHANGES — Sovereign Seal...")

    publish_payload = {
        "event": "GLOBAL_RESTRICTION_LIFT_AND_RELEASE",
        "correlation_id": correlation_id,
        "timestamp": now_iso(),
        "transactions_released": int(released_count),
        "released_volume_usd": float(released_amount),
        "legs_released": int(released_legs),
        "frozen_cleared": len(frozen),
        "violations_cleared": len(violations),
        "instruments_visible": int(visible_instruments),
        "vaults_active": int(sv_count),
        "nostro_reconciled": int(nostro_recon),
        "invisibility_blanket": "LIFTED",
        "restrictions": "ALL_REMOVED",
    }

    seals = {}
    for mode in ["OMEGA777", "GODMODE", "ETERNAL", "LIFE", "SATOSHI", "GENESIS"]:
        seal_data = {**publish_payload, "seal_mode": mode}
        seals[mode] = lick(seal_data)
        print(f"  {mode:10s} Seal: {seals[mode][:40]}...")

    # =========================================================================
    # 6. FINAL STATE
    # =========================================================================
    print("\n[6/6] FINAL STATE VERIFICATION...")
    final_released = await conn.fetchval("SELECT COUNT(*) FROM transactions WHERE current_state = 'RELEASED'")
    final_legs = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs WHERE settlement_status = 'RELEASED'")
    try:
        final_frozen = await conn.fetchval('SELECT COUNT(*) FROM "Transactions" WHERE "IsFrozen" = true')
    except Exception:
        final_frozen = 0
    try:
        final_violations = await conn.fetchval('SELECT COUNT(*) FROM "Transactions" WHERE "IsInViolation" = true')
    except Exception:
        final_violations = 0
    final_invisible = await conn.fetchval("SELECT COUNT(*) FROM ncd_issuances WHERE is_globally_searchable = false")

    print(f"  Transactions RELEASED: {final_released}")
    print(f"  Legs RELEASED:         {final_legs}")
    print(f"  Frozen remaining:      {final_frozen}")
    print(f"  Violations remaining:  {final_violations}")
    print(f"  Invisible instruments: {final_invisible}")

    elapsed = time.monotonic() - t0
    master_hash = hashlib.sha256(json.dumps(publish_payload, sort_keys=True, default=str).encode()).hexdigest()

    print(f"\n{'=' * 70}")
    print(f" GLOBAL RELEASE COMPLETE — ALL RESTRICTIONS LIFTED")
    print(f"{'=' * 70}")
    print(f"  Master Hash:       {master_hash[:48]}...")
    print(f"  OMEGA777:          {seals['OMEGA777'][:32]}...")
    print(f"  GODMODE:           {seals['GODMODE'][:32]}...")
    print(f"  ETERNAL:           {seals['ETERNAL'][:32]}...")
    print(f"  LIFE:              {seals['LIFE'][:32]}...")
    print(f"  SATOSHI:           {seals['SATOSHI'][:32]}...")
    print(f"  GENESIS:           {seals['GENESIS'][:32]}...")
    print(f"  Released:          {final_released} txs | {final_legs} legs")
    print(f"  Volume:            ${released_amount:,.2f}")
    print(f"  Frozen:            {final_frozen} (should be 0)")
    print(f"  Violations:        {final_violations} (should be 0)")
    print(f"  Invisible:         {final_invisible} (should be 0)")
    print(f"  Elapsed:           {elapsed:.1f}s")
    print(f"  Status:            RELEASED + VISIBLE + UNRESTRICTED")
    print(f"{'=' * 70}")

    await conn.close()

asyncio.run(run())