import asyncio
import datetime
import json
import os
import uuid

import asyncpg

NEW_ACC = "10277185279"
NEW_BIC = "SBZAZAJJ"
NEW_BANK = "Standard Bank of South Africa Limited"
NEW_BR = "051001"
BEN_TEXT = "BEN-BWMAIDEN-STDBANK-SIG-001"
EMP_ID = "EMP-001"
NAME = "Bryan Wayne Maiden"


async def run():
    conn = await asyncpg.connect(os.environ["KORENET_CRM_PG_CONNECTION_STRING"])
    try:
        async with conn.transaction():
            # capture before-state for reversibility
            before = await conn.fetchrow(
                "SELECT employee_id,account_number,bank_name,swift_bic,branch_code,beneficiary_id FROM crm_payroll_employees WHERE employee_id=$1",
                EMP_ID,
            )
            print("BEFORE EMP-001:", dict(before))

            # idempotent: find existing Std Bank signature beneficiary
            ben = await conn.fetchrow(
                "SELECT id FROM crm_beneficiaries WHERE beneficiary_id=$1 OR account_number=$2",
                BEN_TEXT,
                NEW_ACC,
            )
            if ben:
                ben_id = ben["id"]
                print("Reusing existing beneficiary:", ben_id)
            else:
                ben_id = uuid.uuid4()
                await conn.execute(
                    """INSERT INTO crm_beneficiaries
                       (id,beneficiary_id,name,account_number,bic,swift_code,bank_name,branch_code,
                        beneficiary_type,status,country,currency,screening_status,reference,
                        beneficiary_account_name,tenant_id,created_at,updated_at)
                       VALUES ($1,$2,$3,$4,$5,$5,$6,$7,'INDIVIDUAL','ACTIVE','ZA','ZAR','CLEAR',
                        'TRUSTED_SIGNATURE_ACCOUNT',$3,'kore-collective',NOW(),NOW())""",
                    ben_id,
                    BEN_TEXT,
                    NAME,
                    NEW_ACC,
                    NEW_BIC,
                    NEW_BANK,
                    NEW_BR,
                )
                print("Inserted new trusted beneficiary:", ben_id, BEN_TEXT)

            # repoint EMP-001 to the Standard Bank signature account
            await conn.execute(
                """UPDATE crm_payroll_employees
                   SET account_number=$2, bank_name=$3, swift_bic=$4, branch_code=$5,
                       beneficiary_id=$6, updated_at=NOW()
                   WHERE employee_id=$1""",
                EMP_ID,
                NEW_ACC,
                NEW_BANK,
                NEW_BIC,
                NEW_BR,
                ben_id,
            )

            after = await conn.fetchrow(
                "SELECT employee_id,account_number,bank_name,swift_bic,branch_code,beneficiary_id FROM crm_payroll_employees WHERE employee_id=$1",
                EMP_ID,
            )
            print("AFTER  EMP-001:", dict(after))

            # write reversibility snapshot to artifact (outside txn effect, but capture now)
            snap = {
                "reverted_to": dict(before),
                "applied": dict(after),
                "ts": datetime.datetime.utcnow().isoformat() + "Z",
            }
        with open(
            "artifacts/crm_emp001_repoint_snapshot.json", "w", encoding="utf-8"
        ) as f:
            json.dump(snap, f, indent=2, default=str)
        print("Snapshot written: artifacts/crm_emp001_repoint_snapshot.json")
        print("SYNC OK")
    finally:
        await conn.close()


asyncio.run(run())
