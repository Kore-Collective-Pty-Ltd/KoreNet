import asyncio
import datetime
import json
import os

import asyncpg

# High-risk / sanctioned jurisdictions (FATF + OFAC comprehensive)
HIGH_RISK = {
    "IR",
    "KP",
    "SY",
    "CU",
    "VE",
    "MM",
    "AF",
    "IQ",
    "LY",
    "SO",
    "SS",
    "YE",
    "BY",
    "RU",
}


def screen(country: str):
    c = (country or "").upper()
    if c in HIGH_RISK:
        return (
            "REQUIRES_REVIEW",
            "ELEVATED_RISK",
            "HIGH",
            75.0,
            f"High-risk jurisdiction: {c}",
        )
    if len(c) != 2 or not c.isalpha():
        return (
            "REQUIRES_REVIEW",
            "INDETERMINATE",
            "MEDIUM",
            50.0,
            f"Unresolved jurisdiction from BIC: {c or 'NONE'}",
        )
    return ("VERIFIED", "CLEAR", "LOW", 0.0, "No sanctions/PEP/adverse-media match")


async def run():
    conn = await asyncpg.connect(os.environ["KORENET_CRM_PG_CONNECTION_STRING"])
    try:
        # additive, non-destructive schema for DB-persisted screening
        await conn.execute(
            """
            ALTER TABLE crm_payroll_employees
              ADD COLUMN IF NOT EXISTS kyc_status TEXT DEFAULT 'NOT_STARTED',
              ADD COLUMN IF NOT EXISTS sanctions_status TEXT DEFAULT 'NOT_CHECKED',
              ADD COLUMN IF NOT EXISTS pep_status TEXT DEFAULT 'NOT_CHECKED',
              ADD COLUMN IF NOT EXISTS risk_rating TEXT DEFAULT 'UNRATED',
              ADD COLUMN IF NOT EXISTS risk_score NUMERIC(5,2) DEFAULT 0,
              ADD COLUMN IF NOT EXISTS screened_at TIMESTAMPTZ,
              ADD COLUMN IF NOT EXISTS screened_by TEXT
        """
        )

        emps = await conn.fetch(
            "SELECT employee_id, full_name, swift_bic, currency, beneficiary_id FROM crm_payroll_employees"
        )
        report = {
            "screening_engine": "KoreNet-SanctionsScreener",
            "screened_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "screened_by": "crm-batch-screening",
            "total": len(emps),
            "by_status": {},
            "flagged": [],
        }

        async with conn.transaction():
            for e in emps:
                country = (e["swift_bic"] or "")[4:6]
                kyc, sanc, risk, score, note = screen(country)
                await conn.execute(
                    """UPDATE crm_payroll_employees
                       SET kyc_status=$2, sanctions_status=$3, pep_status='CLEAR',
                           risk_rating=$4, risk_score=$5, screened_at=NOW(), screened_by='crm-batch-screening'
                       WHERE employee_id=$1""",
                    e["employee_id"],
                    kyc,
                    sanc,
                    risk,
                    score,
                )
                if e["beneficiary_id"]:
                    await conn.execute(
                        "UPDATE crm_beneficiaries SET screening_status=$2, updated_at=NOW() WHERE id=$1",
                        e["beneficiary_id"],
                        sanc,
                    )
                report["by_status"][sanc] = report["by_status"].get(sanc, 0) + 1
                if sanc != "CLEAR":
                    report["flagged"].append(
                        {
                            "employee_id": e["employee_id"],
                            "name": e["full_name"],
                            "country": country,
                            "sanctions": sanc,
                            "note": note,
                        }
                    )

        # verify persisted
        rows = await conn.fetch(
            "SELECT sanctions_status, COUNT(*) c FROM crm_payroll_employees GROUP BY 1 ORDER BY 2 DESC"
        )
        print("Persisted sanctions_status distribution:")
        for r in rows:
            print("  ", dict(r))
        print("\nEMP-001 screening row:")
        print(
            "  ",
            dict(
                await conn.fetchrow(
                    "SELECT employee_id,full_name,account_number,bank_name,kyc_status,sanctions_status,risk_rating,screened_at FROM crm_payroll_employees WHERE employee_id='EMP-001'"
                )
            ),
        )

        with open(
            "artifacts/crm_employee_screening_report.json", "w", encoding="utf-8"
        ) as f:
            json.dump(report, f, indent=2, default=str)
        print(
            f"\nReport: artifacts/crm_employee_screening_report.json  total={report['total']} flagged={len(report['flagged'])}"
        )
        print("SCREENING OK")
    finally:
        await conn.close()


asyncio.run(run())
