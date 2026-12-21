import asyncio
import os
import uuid
from datetime import datetime, timezone

import asyncpg
from korenet_infrastructure.gates.autonomy_latch import require_autonomy

KORENET_DSN = os.environ.get("KORENET_PG_CONNECTION_STRING", "")
CRM_DSN = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")

print(f"KORENET_DSN prefix: {KORENET_DSN[:50]}")
print(f"CRM_DSN prefix: {CRM_DSN[:50]}")

base_dsn = KORENET_DSN.rsplit("/", 1)[0]
print(f"Base DSN: {base_dsn[:60]}")

vault_dsn = base_dsn + "/korenet"
payments_dsn = base_dsn + "/korenet_payments"


async def main():
    # Load vaults
    require_autonomy(cursor, "pg_misc__direct_import")
    vault_pool = await asyncpg.create_pool(
        dsn=vault_dsn, ssl="require", min_size=1, max_size=1, command_timeout=30
    )
    async with vault_pool.acquire() as c:
        vaults = await c.fetch(
            "SELECT id, vault_name, balance, currency, custodian, owner_id FROM vaults ORDER BY id"
        )
        print(f"Loaded {len(vaults)} vaults")
    await vault_pool.close()

    # Load cases
    pay_pool = await asyncpg.create_pool(
        dsn=payments_dsn, ssl="require", min_size=1, max_size=1, command_timeout=30
    )
    async with pay_pool.acquire() as c:
        cases = await c.fetch(
            "SELECT id, case_type, status, created_at, severity FROM cases ORDER BY created_at"
        )
        print(f"Loaded {len(cases)} cases")
    await pay_pool.close()

    # Write to CRM
    crm_pool = await asyncpg.create_pool(
        dsn=CRM_DSN, ssl="require", min_size=1, max_size=1, command_timeout=30
    )
    imported_bens = 0
    imported_payments = 0
    async with crm_pool.acquire() as c:
        async with c.transaction():
            for v in vaults:
                try:
                    await c.execute(
                        """
                        INSERT INTO crm_beneficiaries
                        (beneficiary_id, name, account_number, bic, bank_name,
                         branch_code, beneficiary_type, status, country, currency,
                         email, phone, reference, tenant_id)
                        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14)
                        ON CONFLICT (beneficiary_id) DO UPDATE SET
                          name=EXCLUDED.name,
                          bank_name=EXCLUDED.bank_name,
                          status=EXCLUDED.status,
                          updated_at=NOW()
                    """,
                        str(v["id"]),
                        v["vault_name"] or str(v["id"]),
                        str(v["id"]),
                        "",
                        v.get("custodian") or "KoreNet",
                        "",
                        "CORPORATE",
                        "ACTIVE",
                        "ZA",
                        v.get("currency") or "ZAR",
                        None,
                        None,
                        None,
                        v.get("owner_id") or "",
                    )
                    imported_bens += 1
                    print(f"  Vault: {v['vault_name']}")
                except Exception as e:
                    print(f"  ERR vault {v['id']}: {e}")

            ben_row = await c.fetchrow("SELECT id FROM crm_beneficiaries LIMIT 1")
            if ben_row:
                for case in cases:
                    try:
                        payment_ref = f"CASE-{str(case['id'])[:12].upper()}"
                        await c.execute(
                            """
                            INSERT INTO crm_payments
                            (payment_ref, beneficiary_id, amount, currency, status,
                             payment_type, value_date, narrative)
                            VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
                            ON CONFLICT (payment_ref) DO NOTHING
                        """,
                            payment_ref,
                            ben_row["id"],
                            0.0,
                            "ZAR",
                            "PENDING",
                            "CASE",
                            (
                                case.get("created_at").date()
                                if case.get("created_at")
                                else None
                            ),
                            f"Payment case {case.get('case_type')}/sev {case.get('severity')}",
                        )
                        imported_payments += 1
                    except Exception as e:
                        print(f"  ERR case {case['id']}: {e}")

    await crm_pool.close()
    print(
        f"\nResult: {imported_bens} beneficiaries, {imported_payments} payments imported"
    )


asyncio.run(main())
