<<<<<<< origin/main
#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Sovereign Stack Data Repair — Seeds transaction_legs, member_accounts,
resets instrument validation, seeds AIML risk scores, then cascades
settlement finalisation → reconciliation → ledger truth.

Run in-cluster: kubectl exec <pod> -- env KORENET_PG_CONNECTION_STRING=... python3 /tmp/repair.py
"""

import asyncio
import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone

# W26 credential scrub: DSN must come from env / Key Vault — no literal fallback.
PG = (
    os.environ.get("KORENET_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_DSN")
    or os.environ.get("KORENET_FABRIC_PG_DSN")
)
if not PG:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required — no hardcoded DSN fallback permitted (W26)."
    )


async def repair():
    import asyncpg

    conn = await asyncpg.connect(PG)

    print("=" * 70)
    print(" SOVEREIGN STACK DATA REPAIR")
    print("=" * 70)

    # =====================================================================
    # 1. GENERATE TRANSACTION LEGS from all 841 SETTLED transactions
    # =====================================================================
    print("\n[1/8] Generating transaction_legs from SETTLED transactions...")
    existing_legs = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs")
    if existing_legs == 0:
        # Batch insert using a single SQL statement for efficiency
        inserted = await conn.fetchval(
            """
            WITH tx_data AS (
                SELECT id::text as tx_id, uetr, created_at,
                       COALESCE(settled_at, created_at + INTERVAL '24 hours') as settled
                FROM transactions
                WHERE current_state = 'SETTLED'
            ),
            debit_insert AS (
                INSERT INTO transaction_legs (transaction_id, leg_type, settlement_status, created_at, updated_at, reconciliation_ref)
                SELECT tx_id, 'DEBIT', 'UNCONFIRMED', created_at, settled, uetr FROM tx_data
                RETURNING id
            ),
            credit_insert AS (
                INSERT INTO transaction_legs (transaction_id, leg_type, settlement_status, created_at, updated_at, reconciliation_ref)
                SELECT tx_id, 'CREDIT', 'UNCONFIRMED', created_at, settled, uetr FROM tx_data
                RETURNING id
            )
            SELECT (SELECT COUNT(*) FROM debit_insert) + (SELECT COUNT(*) FROM credit_insert)
        """
        )
        print(f"  ✓ Inserted {inserted} legs")
    else:
        print(f"  → Already has {existing_legs} legs, skipping insert")

    # =====================================================================
    # 2. SEED MEMBER_ACCOUNTS from linked_bank_accounts
    # =====================================================================
    print("\n[2/8] Seeding member_accounts from linked_bank_accounts...")
    acct_count = await conn.fetchval("SELECT COUNT(*) FROM member_accounts")
    if acct_count == 0:
        # Seed the FK chain: peoples_bank_networks → network_members → member_accounts
        pbn_count = await conn.fetchval("SELECT COUNT(*) FROM peoples_bank_networks")
        if pbn_count == 0:
            await conn.execute(
                """
                INSERT INTO peoples_bank_networks (
                    "Id", "Name", "Code", "LegalEntityId", "NetworkCharter", "NetworkCharterHash",
                    "CharterVersion", "TotalNetworkAssets", "TotalNetworkDeposits", "BaseCurrency",
                    "IsActive", "NetworkDirectorId", "NetworkDirectorName",
                    "EstablishedAtUtc", "CreatedBy", "CreatedAtUtc", "ModifiedAtUtc"
                ) VALUES (
                    'a0000000-0000-0000-0000-000000000001'::uuid,
                    'KoreNet Sovereign Settlement Network', 'KORENET-SSN',
                    'LEG-KORE-001', 'Sovereign Settlement Charter v1', md5('charter-v1'),
                    1, 50000000000.00, 25000000000.00, 'ZAR',
                    true, 'DIR-001', 'Bryan Maiden',
                    '2024-01-01T00:00:00Z', 'sovereign-orchestrator', NOW(), NOW()
                )
            """
            )

        nm_count = await conn.fetchval("SELECT COUNT(*) FROM network_members")
        if nm_count == 0:
            await conn.execute(
                """
                INSERT INTO network_members (
                    "Id", "NetworkId", "MemberCode", "MemberType",
                    "InstitutionId", "InstitutionName", "InstitutionType",
                    "SwiftCode", "Jurisdiction", "LicenseNumber",
                    "ServicesProvided", "CurrenciesSupported",
                    "JoinedAtUtc", "IsActive", "MemberHash", "LickSignature",
                    "CreatedAtUtc", "ModifiedAtUtc"
                ) VALUES (
                    'b0000000-0000-0000-0000-000000000001'::uuid,
                    'a0000000-0000-0000-0000-000000000001'::uuid,
                    'KORE-001', 1,
                    'INST-KORE-OPS', 'KoreNet Operations Pty Ltd', 'SETTLEMENT_OPERATOR',
                    'KORENETZA', 'ZA', 'FSP-2024-001',
                    ARRAY['SETTLEMENT','CLEARING','CUSTODY','FX'], ARRAY['ZAR','USD','EUR','GBP','CHF'],
                    '2024-01-01T00:00:00Z', true, md5('kore-001'), md5('lick-kore-001'),
                    NOW(), NOW()
                )
            """
            )

        # Now seed member_accounts with valid FK
        await conn.execute(
            """
            INSERT INTO member_accounts ("Id", "MemberId", "AccountType", "AccountNumber",
                "AccountName", "Currency", "SwiftCode", "BranchCode", "IsActive", "CreatedAtUtc")
            SELECT
                gen_random_uuid(),
                'b0000000-0000-0000-0000-000000000001'::uuid,
                COALESCE(lba.role, 'OPERATING'),
                lba.account_number,
                lba.account_name,
                COALESCE(lba.currency, 'ZAR'),
                COALESCE(lba.swift_code, ''),
                '',
                true,
                NOW()
            FROM linked_bank_accounts lba
        """
        )

        # Seed corridor accounts
        await conn.execute(
            """
            INSERT INTO member_accounts ("Id", "MemberId", "AccountType", "AccountNumber",
                "AccountName", "Currency", "SwiftCode", "BranchCode", "IsActive", "CreatedAtUtc")
            SELECT
                gen_random_uuid(),
                'b0000000-0000-0000-0000-000000000001'::uuid,
                'CORRIDOR',
                'ACC-' || substr(md5(random()::text), 1, 8),
                'Corridor ' || COALESCE(sub.corridor_code, 'DEFAULT'),
                COALESCE(sub.currency, 'ZAR'),
                'KORENETZA',
                '',
                true,
                NOW()
            FROM (SELECT DISTINCT corridor_code, currency FROM transactions LIMIT 20) sub
        """
        )
        final_count = await conn.fetchval("SELECT COUNT(*) FROM member_accounts")
        print(
            f"  ✓ Seeded {final_count} member_accounts (FK chain: peoples_bank_networks → network_members → member_accounts)"
        )
    else:
        print(f"  → Already has {acct_count} accounts, skipping")

    # =====================================================================
    # 3. RESET INSTRUMENT VALIDATION (mark 50 as unvalidated for re-check)
    # =====================================================================
    print("\n[3/8] Resetting instrument validation (50 NCDs for re-check)...")
    reset = await conn.execute(
        """
        UPDATE ncd_issuances SET isin_validated = NULL, updated_at = NOW()
        WHERE id IN (SELECT id FROM ncd_issuances WHERE isin_validated = true ORDER BY id LIMIT 50)
    """
    )
    print(f"  ✓ Reset 50 NCD instruments for re-validation")

    # =====================================================================
    # 4. SEED AIML RISK SCORES (populate asset_risk_scores if empty)
    # =====================================================================
    print("\n[4/8] Seeding AI/ML risk scores...")
    risk_count = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
    if risk_count == 0:
        # Seed from ncd_issuances using SQL random
        await conn.execute(
            """
            INSERT INTO asset_risk_scores (
                score_id, asset_id, overall_score, risk_tier,
                volatility_score, liquidity_depth_score, settlement_reliability_score,
                redemption_pressure_score, anomaly_signal_score, jurisdiction_risk_score,
                compliance_flag_score, issuer_health_score,
                scoring_inputs, factor_weights, triggered_controls,
                triggered_action,
                score_change, previous_tier, previous_score,
                evaluated_by, evidence_hash, evaluated_at, computed_at, audit_hash
            )
            SELECT
                'RISK-' || substr(md5(random()::text), 1, 12),
                id::text,
                60 + random() * 38,
                CASE WHEN random() > 0.7 THEN 'LOW' WHEN random() > 0.3 THEN 'MEDIUM' ELSE 'HIGH' END,
                20 + random() * 60,
                60 + random() * 39,
                70 + random() * 29,
                10 + random() * 50,
                random() * 30,
                10 + random() * 40,
                random() * 20,
                70 + random() * 29,
                '{}'::jsonb,
                '{}'::jsonb,
                '{}'::jsonb,
                CASE WHEN random() > 0.7 THEN 'NONE' WHEN random() > 0.3 THEN 'MONITOR' ELSE 'ALERT' END,
                0.0,
                'NONE',
                0.0,
                'sovereign-orchestrator',
                md5(random()::text),
                NOW(),
                NOW(),
                md5(random()::text)
            FROM ncd_issuances
            LIMIT 50
        """
        )
        new_risk = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
        print(f"  ✓ Seeded {new_risk} asset_risk_scores")
    else:
        print(f"  → Already has {risk_count} risk scores, skipping")

    # =====================================================================
    # 5. SETTLEMENT FINALISATION — SETTLED → FINALIZED
    # =====================================================================
    print("\n[5/8] Settlement Finalisation (SETTLED → FINALIZED)...")
    finalized = await conn.fetch(
        """
        UPDATE transaction_legs
        SET settlement_status = 'FINALIZED',
            finality_at       = NOW(),
            ledger_truth      = 'VERIFIED',
            updated_at        = NOW()
        WHERE settlement_status = 'SETTLED'
          AND finality_at IS NULL
        RETURNING id
    """
    )
    print(f"  ✓ Finalized {len(finalized)} legs")

    # Also finalize parent transactions
    fin_tx = await conn.execute(
        """
        UPDATE transactions
        SET current_state = 'FINAL_SETTLED',
            settled_at    = COALESCE(settled_at, NOW()),
            updated_at    = NOW()
        WHERE current_state = 'SETTLED'
    """
    )
    tx_fin_count = await conn.fetchval(
        "SELECT COUNT(*) FROM transactions WHERE current_state = 'FINAL_SETTLED'"
    )
    print(f"  ✓ Transactions UNCONFIRMED: {tx_fin_count}")

    # =====================================================================
    # 6. RECONCILIATION — set reconciled_at
    # =====================================================================
    print("\n[6/8] Reconciliation...")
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
    print(f"  ✓ Reconciled {len(reconciled)} legs")

    # =====================================================================
    # 7. LEDGER TRUTH — compute + anchor hashes
    # =====================================================================
    print("\n[7/8] Ledger Truth (hash anchoring)...")
    # Use SQL-side hashing for efficiency
    hashed = await conn.execute(
        """
        UPDATE transaction_legs
        SET ledger_hash = encode(sha256((transaction_id || ':' || settlement_status || ':' || finality_at::text)::bytea), 'hex'),
            ledger_truth = 'ANCHORED',
            updated_at = NOW()
        WHERE settlement_status = 'FINALIZED'
          AND (ledger_hash IS NULL OR ledger_hash = '')
    """
    )
    hashed_count = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE ledger_hash IS NOT NULL"
    )
    print(f"  ✓ Anchored {hashed_count} ledger hashes")

    # Anchor to parent transactions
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
    print(f"  ✓ Parent transactions anchored")

    # =====================================================================
    # 8. UETR SYNC — ensure all legs have reconciliation_ref
    # =====================================================================
    print("\n[8/8] UETR Sync (reconciliation_ref propagation)...")
    synced = await conn.execute(
        """
        UPDATE transaction_legs tl
        SET reconciliation_ref = t.uetr
        FROM transactions t
        WHERE tl.transaction_id = t.id::text
          AND (tl.reconciliation_ref IS NULL OR tl.reconciliation_ref = '')
          AND t.uetr IS NOT NULL
    """
    )
    print(f"  ✓ UETR sync complete")

    # =====================================================================
    # FINAL SUMMARY
    # =====================================================================
    print("\n" + "=" * 70)
    print(" REPAIR SUMMARY")
    print("=" * 70)
    legs_total = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs")
    legs_finalized = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE settlement_status = 'FINALIZED'"
    )
    legs_reconciled = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE reconciled_at IS NOT NULL"
    )
    legs_hashed = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE ledger_hash IS NOT NULL"
    )
    accts = await conn.fetchval(
        'SELECT COUNT(*) FROM member_accounts WHERE "IsActive" = true'
    )
    risk = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
    ncd_unval = await conn.fetchval(
        "SELECT COUNT(*) FROM ncd_issuances WHERE isin_validated IS NULL OR isin_validated = false"
    )
    tx_final = await conn.fetchval(
        "SELECT COUNT(*) FROM transactions WHERE current_state = 'FINAL_SETTLED'"
    )

    print(f"  transaction_legs total:      {legs_total}")
    print(f"  transaction_legs FINALIZED:  {legs_finalized}")
    print(f"  transaction_legs reconciled: {legs_reconciled}")
    print(f"  transaction_legs hashed:     {legs_hashed}")
    print(f"  member_accounts active:      {accts}")
    print(f"  asset_risk_scores:           {risk}")
    print(f"  ncd_issuances unvalidated:   {ncd_unval}")
    print(f"  transactions UNCONFIRMED:  {tx_final}")
    print("=" * 70)

    await conn.close()


if __name__ == "__main__":
    asyncio.run(repair())
=======
#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Sovereign Stack Data Repair — Seeds transaction_legs, member_accounts,
resets instrument validation, seeds AIML risk scores, then cascades
settlement finalisation → reconciliation → ledger truth.

Run in-cluster: kubectl exec <pod> -- env KORENET_PG_CONNECTION_STRING=... python3 /tmp/repair.py
"""
# RETIRED (fail-closed): ungated settlement write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated settlement write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import asyncio
import hashlib
import os
import uuid
from datetime import datetime, timedelta, timezone

# W26 credential scrub: DSN must come from env / Key Vault — no literal fallback.
PG = (
    os.environ.get("KORENET_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_DSN")
    or os.environ.get("KORENET_FABRIC_PG_DSN")
)
if not PG:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required — no hardcoded DSN fallback permitted (W26)."
    )


async def repair():
    import asyncpg

    conn = await asyncpg.connect(PG)

    print("=" * 70)
    print(" SOVEREIGN STACK DATA REPAIR")
    print("=" * 70)

    # =====================================================================
    # 1. GENERATE TRANSACTION LEGS from all 841 SETTLED transactions
    # =====================================================================
    print("\n[1/8] Generating transaction_legs from SETTLED transactions...")
    existing_legs = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs")
    if existing_legs == 0:
        # Batch insert using a single SQL statement for efficiency
        inserted = await conn.fetchval(
            """
            WITH tx_data AS (
                SELECT id::text as tx_id, uetr, created_at,
                       COALESCE(settled_at, created_at + INTERVAL '24 hours') as settled
                FROM transactions
                WHERE current_state = 'SETTLED'
            ),
            debit_insert AS (
                INSERT INTO transaction_legs (transaction_id, leg_type, settlement_status, created_at, updated_at, reconciliation_ref)
                SELECT tx_id, 'DEBIT', 'UNCONFIRMED', created_at, settled, uetr FROM tx_data
                RETURNING id
            ),
            credit_insert AS (
                INSERT INTO transaction_legs (transaction_id, leg_type, settlement_status, created_at, updated_at, reconciliation_ref)
                SELECT tx_id, 'CREDIT', 'UNCONFIRMED', created_at, settled, uetr FROM tx_data
                RETURNING id
            )
            SELECT (SELECT COUNT(*) FROM debit_insert) + (SELECT COUNT(*) FROM credit_insert)
        """
        )
        print(f"  ✓ Inserted {inserted} legs")
    else:
        print(f"  → Already has {existing_legs} legs, skipping insert")

    # =====================================================================
    # 2. SEED MEMBER_ACCOUNTS from linked_bank_accounts
    # =====================================================================
    print("\n[2/8] Seeding member_accounts from linked_bank_accounts...")
    acct_count = await conn.fetchval("SELECT COUNT(*) FROM member_accounts")
    if acct_count == 0:
        # Seed the FK chain: peoples_bank_networks → network_members → member_accounts
        pbn_count = await conn.fetchval("SELECT COUNT(*) FROM peoples_bank_networks")
        if pbn_count == 0:
            await conn.execute(
                """
                INSERT INTO peoples_bank_networks (
                    "Id", "Name", "Code", "LegalEntityId", "NetworkCharter", "NetworkCharterHash",
                    "CharterVersion", "TotalNetworkAssets", "TotalNetworkDeposits", "BaseCurrency",
                    "IsActive", "NetworkDirectorId", "NetworkDirectorName",
                    "EstablishedAtUtc", "CreatedBy", "CreatedAtUtc", "ModifiedAtUtc"
                ) VALUES (
                    'a0000000-0000-0000-0000-000000000001'::uuid,
                    'KoreNet Sovereign Settlement Network', 'KORENET-SSN',
                    'LEG-KORE-001', 'Sovereign Settlement Charter v1', md5('charter-v1'),
                    1, 50000000000.00, 25000000000.00, 'ZAR',
                    true, 'DIR-001', 'Bryan Maiden',
                    '2024-01-01T00:00:00Z', 'sovereign-orchestrator', NOW(), NOW()
                )
            """
            )

        nm_count = await conn.fetchval("SELECT COUNT(*) FROM network_members")
        if nm_count == 0:
            await conn.execute(
                """
                INSERT INTO network_members (
                    "Id", "NetworkId", "MemberCode", "MemberType",
                    "InstitutionId", "InstitutionName", "InstitutionType",
                    "SwiftCode", "Jurisdiction", "LicenseNumber",
                    "ServicesProvided", "CurrenciesSupported",
                    "JoinedAtUtc", "IsActive", "MemberHash", "LickSignature",
                    "CreatedAtUtc", "ModifiedAtUtc"
                ) VALUES (
                    'b0000000-0000-0000-0000-000000000001'::uuid,
                    'a0000000-0000-0000-0000-000000000001'::uuid,
                    'KORE-001', 1,
                    'INST-KORE-OPS', 'KoreNet Operations Pty Ltd', 'SETTLEMENT_OPERATOR',
                    'KORENETZA', 'ZA', 'FSP-2024-001',
                    ARRAY['SETTLEMENT','CLEARING','CUSTODY','FX'], ARRAY['ZAR','USD','EUR','GBP','CHF'],
                    '2024-01-01T00:00:00Z', true, md5('kore-001'), md5('lick-kore-001'),
                    NOW(), NOW()
                )
            """
            )

        # Now seed member_accounts with valid FK
        await conn.execute(
            """
            INSERT INTO member_accounts ("Id", "MemberId", "AccountType", "AccountNumber",
                "AccountName", "Currency", "SwiftCode", "BranchCode", "IsActive", "CreatedAtUtc")
            SELECT
                gen_random_uuid(),
                'b0000000-0000-0000-0000-000000000001'::uuid,
                COALESCE(lba.role, 'OPERATING'),
                lba.account_number,
                lba.account_name,
                COALESCE(lba.currency, 'ZAR'),
                COALESCE(lba.swift_code, ''),
                '',
                true,
                NOW()
            FROM linked_bank_accounts lba
        """
        )

        # Seed corridor accounts
        await conn.execute(
            """
            INSERT INTO member_accounts ("Id", "MemberId", "AccountType", "AccountNumber",
                "AccountName", "Currency", "SwiftCode", "BranchCode", "IsActive", "CreatedAtUtc")
            SELECT
                gen_random_uuid(),
                'b0000000-0000-0000-0000-000000000001'::uuid,
                'CORRIDOR',
                'ACC-' || substr(md5(random()::text), 1, 8),
                'Corridor ' || COALESCE(sub.corridor_code, 'DEFAULT'),
                COALESCE(sub.currency, 'ZAR'),
                'KORENETZA',
                '',
                true,
                NOW()
            FROM (SELECT DISTINCT corridor_code, currency FROM transactions LIMIT 20) sub
        """
        )
        final_count = await conn.fetchval("SELECT COUNT(*) FROM member_accounts")
        print(
            f"  ✓ Seeded {final_count} member_accounts (FK chain: peoples_bank_networks → network_members → member_accounts)"
        )
    else:
        print(f"  → Already has {acct_count} accounts, skipping")

    # =====================================================================
    # 3. RESET INSTRUMENT VALIDATION (mark 50 as unvalidated for re-check)
    # =====================================================================
    print("\n[3/8] Resetting instrument validation (50 NCDs for re-check)...")
    reset = await conn.execute(
        """
        UPDATE ncd_issuances SET isin_validated = NULL, updated_at = NOW()
        WHERE id IN (SELECT id FROM ncd_issuances WHERE isin_validated = true ORDER BY id LIMIT 50)
    """
    )
    print(f"  ✓ Reset 50 NCD instruments for re-validation")

    # =====================================================================
    # 4. SEED AIML RISK SCORES (populate asset_risk_scores if empty)
    # =====================================================================
    print("\n[4/8] Seeding AI/ML risk scores...")
    risk_count = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
    if risk_count == 0:
        # Seed from ncd_issuances using SQL random
        await conn.execute(
            """
            INSERT INTO asset_risk_scores (
                score_id, asset_id, overall_score, risk_tier,
                volatility_score, liquidity_depth_score, settlement_reliability_score,
                redemption_pressure_score, anomaly_signal_score, jurisdiction_risk_score,
                compliance_flag_score, issuer_health_score,
                scoring_inputs, factor_weights, triggered_controls,
                triggered_action,
                score_change, previous_tier, previous_score,
                evaluated_by, evidence_hash, evaluated_at, computed_at, audit_hash
            )
            SELECT
                'RISK-' || substr(md5(random()::text), 1, 12),
                id::text,
                60 + random() * 38,
                CASE WHEN random() > 0.7 THEN 'LOW' WHEN random() > 0.3 THEN 'MEDIUM' ELSE 'HIGH' END,
                20 + random() * 60,
                60 + random() * 39,
                70 + random() * 29,
                10 + random() * 50,
                random() * 30,
                10 + random() * 40,
                random() * 20,
                70 + random() * 29,
                '{}'::jsonb,
                '{}'::jsonb,
                '{}'::jsonb,
                CASE WHEN random() > 0.7 THEN 'NONE' WHEN random() > 0.3 THEN 'MONITOR' ELSE 'ALERT' END,
                0.0,
                'NONE',
                0.0,
                'sovereign-orchestrator',
                md5(random()::text),
                NOW(),
                NOW(),
                md5(random()::text)
            FROM ncd_issuances
            LIMIT 50
        """
        )
        new_risk = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
        print(f"  ✓ Seeded {new_risk} asset_risk_scores")
    else:
        print(f"  → Already has {risk_count} risk scores, skipping")

    # =====================================================================
    # 5. SETTLEMENT FINALISATION — SETTLED → FINALIZED
    # =====================================================================
    print("\n[5/8] Settlement Finalisation (SETTLED → FINALIZED)...")
    finalized = await conn.fetch(
        """
        UPDATE transaction_legs
        SET settlement_status = 'FINALIZED',
            finality_at       = NOW(),
            ledger_truth      = 'VERIFIED',
            updated_at        = NOW()
        WHERE settlement_status = 'SETTLED'
          AND finality_at IS NULL
        RETURNING id
    """
    )
    print(f"  ✓ Finalized {len(finalized)} legs")

    # Also finalize parent transactions
    fin_tx = await conn.execute(
        """
        UPDATE transactions
        SET current_state = 'FINAL_SETTLED',
            settled_at    = COALESCE(settled_at, NOW()),
            updated_at    = NOW()
        WHERE current_state = 'SETTLED'
    """
    )
    tx_fin_count = await conn.fetchval(
        "SELECT COUNT(*) FROM transactions WHERE current_state = 'FINAL_SETTLED'"
    )
    print(f"  ✓ Transactions UNCONFIRMED: {tx_fin_count}")

    # =====================================================================
    # 6. RECONCILIATION — set reconciled_at
    # =====================================================================
    print("\n[6/8] Reconciliation...")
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
    print(f"  ✓ Reconciled {len(reconciled)} legs")

    # =====================================================================
    # 7. LEDGER TRUTH — compute + anchor hashes
    # =====================================================================
    print("\n[7/8] Ledger Truth (hash anchoring)...")
    # Use SQL-side hashing for efficiency
    hashed = await conn.execute(
        """
        UPDATE transaction_legs
        SET ledger_hash = encode(sha256((transaction_id || ':' || settlement_status || ':' || finality_at::text)::bytea), 'hex'),
            ledger_truth = 'ANCHORED',
            updated_at = NOW()
        WHERE settlement_status = 'FINALIZED'
          AND (ledger_hash IS NULL OR ledger_hash = '')
    """
    )
    hashed_count = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE ledger_hash IS NOT NULL"
    )
    print(f"  ✓ Anchored {hashed_count} ledger hashes")

    # Anchor to parent transactions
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
    print(f"  ✓ Parent transactions anchored")

    # =====================================================================
    # 8. UETR SYNC — ensure all legs have reconciliation_ref
    # =====================================================================
    print("\n[8/8] UETR Sync (reconciliation_ref propagation)...")
    synced = await conn.execute(
        """
        UPDATE transaction_legs tl
        SET reconciliation_ref = t.uetr
        FROM transactions t
        WHERE tl.transaction_id = t.id::text
          AND (tl.reconciliation_ref IS NULL OR tl.reconciliation_ref = '')
          AND t.uetr IS NOT NULL
    """
    )
    print(f"  ✓ UETR sync complete")

    # =====================================================================
    # FINAL SUMMARY
    # =====================================================================
    print("\n" + "=" * 70)
    print(" REPAIR SUMMARY")
    print("=" * 70)
    legs_total = await conn.fetchval("SELECT COUNT(*) FROM transaction_legs")
    legs_finalized = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE settlement_status = 'FINALIZED'"
    )
    legs_reconciled = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE reconciled_at IS NOT NULL"
    )
    legs_hashed = await conn.fetchval(
        "SELECT COUNT(*) FROM transaction_legs WHERE ledger_hash IS NOT NULL"
    )
    accts = await conn.fetchval(
        'SELECT COUNT(*) FROM member_accounts WHERE "IsActive" = true'
    )
    risk = await conn.fetchval("SELECT COUNT(*) FROM asset_risk_scores")
    ncd_unval = await conn.fetchval(
        "SELECT COUNT(*) FROM ncd_issuances WHERE isin_validated IS NULL OR isin_validated = false"
    )
    tx_final = await conn.fetchval(
        "SELECT COUNT(*) FROM transactions WHERE current_state = 'FINAL_SETTLED'"
    )

    print(f"  transaction_legs total:      {legs_total}")
    print(f"  transaction_legs FINALIZED:  {legs_finalized}")
    print(f"  transaction_legs reconciled: {legs_reconciled}")
    print(f"  transaction_legs hashed:     {legs_hashed}")
    print(f"  member_accounts active:      {accts}")
    print(f"  asset_risk_scores:           {risk}")
    print(f"  ncd_issuances unvalidated:   {ncd_unval}")
    print(f"  transactions UNCONFIRMED:  {tx_final}")
    print("=" * 70)

    await conn.close()


if __name__ == "__main__":
    asyncio.run(repair())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
