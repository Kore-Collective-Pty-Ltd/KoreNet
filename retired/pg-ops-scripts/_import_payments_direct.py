#!/usr/bin/env python3
"""
Import global_payments_data.json directly into CRM PostgreSQL tables:
  crm_beneficiaries (upsert by account_number)
  crm_payments      (upsert by payment_ref)

Run from inside the CRM pod:
  python3 /tmp/import_payments_direct.py
"""
import asyncio
import json
import os
import sys
import uuid

from korenet_infrastructure.gates.autonomy_latch import require_autonomy

PAYMENTS_FILE = "/tmp/global_payments_data.json"

# Grab DB URL from environment (same as the CRM app)
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    os.environ.get(
        "DB_URL",
        os.environ.get(
            "POSTGRES_URL", os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")
        ),
    ),
)


async def main():
    require_autonomy(cursor, "import_payments_direct")
    import asyncpg  # available in CRM pod

    print("=== Direct CRM Payment Import ===")

    if not DATABASE_URL:
        # Try to read from env as the CRM app does
        print("[ERROR] DATABASE_URL not set. Available env vars:")
        for k, v in os.environ.items():
            if "db" in k.lower() or "postgres" in k.lower() or "sql" in k.lower():
                print(f"  {k}={v[:60]}...")
        sys.exit(1)

    # Load payments
    with open(PAYMENTS_FILE) as f:
        payments = json.load(f)
    print(f"[LOAD] {len(payments)} payments from {PAYMENTS_FILE}")

    conn = await asyncpg.connect(DATABASE_URL)
    try:
        # Count before
        before = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
        ben_before = await conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")
        print(f"[DB] Before: {ben_before} beneficiaries, {before} payments")

        ben_created = 0
        pay_created = 0
        pay_skipped = 0
        errors = 0

        for i, p in enumerate(payments):
            try:
                # â”€â”€ 1. Upsert beneficiary â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
                ben_name = (
                    p.get("beneficiary_name") or p.get("name") or "Unknown"
                ).strip()
                acct = (p.get("account_number") or "").strip()
                swift = (p.get("swift_code") or "").strip()
                bank = (p.get("bank_name") or "").strip()
                country = (p.get("country") or "ZA").strip() or "ZA"
                currency = (p.get("currency") or "ZAR").upper()

                # beneficiary_id key: account_number or name-based slug
                if acct:
                    ben_key = f"IMPORT-{acct}"
                else:
                    ben_key = f"IMPORT-{ben_name.replace(' ','_').upper()[:50]}"

                ben_row = await conn.fetchrow(
                    "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1", ben_key
                )
                if ben_row:
                    ben_id = ben_row["id"]
                else:
                    ben_id = await conn.fetchval(
                        """
                        INSERT INTO crm_beneficiaries
                            (beneficiary_id, name, account_number, bic, bank_name,
                             beneficiary_type, status, country, currency)
                        VALUES ($1,$2,$3,$4,$5,'INSTITUTION','ACTIVE',$6,$7)
                        ON CONFLICT (beneficiary_id) DO UPDATE
                            SET name=EXCLUDED.name
                        RETURNING id
                        """,
                        ben_key,
                        ben_name,
                        acct or None,
                        swift or None,
                        bank or None,
                        country,
                        currency,
                    )
                    ben_created += 1

                # â”€â”€ 2. Upsert payment â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
                source = p.get("source_script") or ""
                ref_base = (
                    source.replace("execute_", "").replace(".py", "").upper()[:80]
                )
                pay_ref = f"IMPORT-{ref_base or ben_key[:40]}-{i+1}"

                amount = p.get("amount", 0) or 0
                p_type = p.get("transfer_type") or "SWIFT"
                rail = p.get("settlement_rail") or ""
                narrative = (p.get("name") or "")[:500]

                existing = await conn.fetchval(
                    "SELECT id FROM crm_payments WHERE payment_ref=$1", pay_ref
                )
                if existing:
                    pay_skipped += 1
                else:
                    await conn.execute(
                        """
                        INSERT INTO crm_payments
                            (payment_ref, beneficiary_id, amount, currency,
                             status, payment_type, narrative)
                        VALUES ($1,$2,$3,$4,'COMPLETED',$5,$6)
                        """,
                        pay_ref,
                        ben_id,
                        amount,
                        currency,
                        p_type,
                        narrative,
                    )
                    pay_created += 1

                if (i + 1) % 50 == 0 or i < 3:
                    print(
                        f"  [{i+1}/{len(payments)}] ben_id={ben_id} ref={pay_ref[:40]}"
                    )

            except Exception as ex:
                errors += 1
                if errors <= 5:
                    print(f"  [ERROR {i+1}] {ex}")

        after_pay = await conn.fetchval("SELECT COUNT(*) FROM crm_payments")
        after_ben = await conn.fetchval("SELECT COUNT(*) FROM crm_beneficiaries")

        print(f"\n=== Import Complete ===")
        print(f"  Beneficiaries created: {ben_created}")
        print(f"  Payments created:      {pay_created}")
        print(f"  Payments skipped:      {pay_skipped}")
        print(f"  Errors:                {errors}")
        print(f"\n  DB after: {after_ben} beneficiaries, {after_pay} payments")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
