"""
Generate an HONEST reconciliation for EMP-001 (Bryan Wayne Maiden) January payroll
to the Standard Bank signature account.

Integrity rules (non-negotiable):
- A leg is only ``CONFIRMED`` when there is an INDEPENDENT bank/external attestation
  (e.g. a bank MT940/credit advice, a verifiable on-chain receipt for the on-chain
  leg). Internal ledger assertions alone are ``UNCONFIRMED``.
- The KMIRROR/ETH leg is an on-chain transfer of a SELF-ISSUED ERC-20 token. Its
  on-chain confirmation is real, but it is NOT a fiat ZAR settlement and does NOT,
  by itself, make funds customer-available at Standard Bank. It is reported as
  on_chain=CONFIRMED, fiat_settlement=NOT_SETTLED.
- This document never asserts "customer visible / spendable" off the back of the
  KMIRROR leg. Customer visibility requires independent Standard Bank confirmation.
"""

import json
import os
<<<<<<< origin/main
import re
import sys
from datetime import datetime, timezone

import asyncpg  # type: ignore

=======
import sys
from datetime import datetime, timezone

>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
SETTLEMENT_FILE = "config/portal/visibility_settlements.json"
KMIRROR_CONTRACT = "0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc"
OUT = "artifacts/reconciliation/emp001_january_honest_reconciliation.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_settlement_record():
    with open(SETTLEMENT_FILE, encoding="utf-8") as f:
        data = json.load(f)
    for s in data.get("settlements", []):
        if s.get("customerId") == "EMP-001" or s.get("reference", "").endswith(
            "EMP-001"
        ):
            return s
    return None


async def load_db():
<<<<<<< origin/main
    dsn = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "")
    if dsn and not re.match(r"(?i)^postgres(ql)?://", dsn):
        # Post-cutover the CRM lives in Azure SQL (KoreNetProd, crm schema);
        # the env var carries an ADO.NET string. Use the shared token-auth
        # MSSQL helper (Scripts/korenet_mssql.py) — never a password path.
        import asyncio

        repo_root = os.environ.get("REPO_ROOT", os.getcwd())
        scripts_dir = os.path.join(repo_root, "Scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import korenet_mssql

        def _query():
            conn = korenet_mssql.connect()
            try:
                cur = conn.cursor()
                cur.execute(
                    "SELECT employee_id, full_name, account_number, bank_name, "
                    "swift_bic, branch_code, currency, kyc_status, sanctions_status, "
                    "risk_rating, beneficiary_id FROM crm.crm_payroll_employees "
                    "WHERE employee_id='EMP-001'"
                )
                cols = [c[0] for c in cur.description]
                row = cur.fetchone()
                emp = dict(zip(cols, row)) if row else None
                ben = None
                if emp and emp.get("beneficiary_id"):
                    cur.execute(
                        "SELECT beneficiary_id, name, account_number, bic, bank_name, "
                        "branch_code, screening_status, status FROM crm.crm_beneficiaries "
                        "WHERE beneficiary_id=?",
                        emp["beneficiary_id"],
                    )
                    cols = [c[0] for c in cur.description]
                    row = cur.fetchone()
                    ben = dict(zip(cols, row)) if row else None
                return emp, ben
            finally:
                conn.close()

        return await asyncio.to_thread(_query)
    if not dsn:
        return None, None
    conn = await asyncpg.connect(dsn)
    try:
        emp = await conn.fetchrow(
            "SELECT employee_id, full_name, account_number, bank_name, swift_bic, "
            "branch_code, currency, kyc_status, sanctions_status, risk_rating, "
            "beneficiary_id FROM crm_payroll_employees WHERE employee_id='EMP-001'"
        )
        ben = None
        if emp and emp["beneficiary_id"]:
            ben = await conn.fetchrow(
                "SELECT beneficiary_id, name, account_number, bic, bank_name, "
                "branch_code, screening_status, status FROM crm_beneficiaries WHERE id=$1",
                emp["beneficiary_id"],
            )
        return (dict(emp) if emp else None), (dict(ben) if ben else None)
    finally:
        await conn.close()
=======
    # CRM lives in Azure SQL (crm schema). Connection string from
    # KORENET_CRM_SQL_CONNECTION_STRING, else the shared Scripts/_sql_env.py
    # resolution (KORENET_SQL_CONNECTION_STRING ...). Optional: no connection
    # string -> (None, None), exactly as before. Read-only SELECTs only.
    import asyncio

    repo_root = os.environ.get("REPO_ROOT", os.getcwd())
    scripts_dir = os.path.join(repo_root, "Scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    from _sql_env import connect as sql_connect
    from _sql_env import try_sql_connection_string

    dsn = (
        os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
        or try_sql_connection_string()
    )
    if not dsn:
        return None, None

    def _query():
        conn = sql_connect(dsn, timeout=30)
        try:
            emp = conn.fetchrow(
                "SELECT employee_id, full_name, account_number, bank_name, swift_bic, "
                "branch_code, currency, kyc_status, sanctions_status, risk_rating, "
                "beneficiary_id FROM crm.crm_payroll_employees "
                "WHERE employee_id='EMP-001'"
            )
            ben = None
            if emp and emp["beneficiary_id"]:
                # crm_payroll_employees.beneficiary_id references crm_beneficiaries.id
                ben = conn.fetchrow(
                    "SELECT beneficiary_id, name, account_number, bic, bank_name, "
                    "branch_code, screening_status, status FROM crm.crm_beneficiaries "
                    "WHERE id=$1",
                    emp["beneficiary_id"],
                )
            return (dict(emp) if emp else None), (dict(ben) if ben else None)
        finally:
            conn.close()

    return await asyncio.to_thread(_query)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f


def build(settlement, emp, ben):
    amount = float(settlement["amount"]) if settlement else None
    ccy = settlement.get("currency") if settlement else "ZAR"
    recon = settlement.get("reconciliation", {}) if settlement else {}
    internal_claimed_credit = recon.get("beneficiary_bank_credit")
    recon_source = recon.get("source")  # e.g. ASSUMED_FULL_BANK_CREDIT

    # Honest classification: the stored record CLAIMS full bank credit, but the
    # basis is "ASSUMED..." with no bank attestation -> UNCONFIRMED for fiat.
    bank_attested = bool(recon_source) and "ASSUMED" not in str(recon_source).upper()

    doc = {
        "document": "EMP-001 January Payroll — Honest Reconciliation",
        "generatedAt": _now(),
        "generatedBy": "honest-reconciliation-generator",
        "subject": {
            "employeeId": "EMP-001",
            "name": (emp or {}).get("full_name", "Bryan Wayne Maiden"),
            "destinationBank": (emp or {}).get("bank_name"),
            "destinationAccount": (emp or {}).get("account_number"),
            "destinationBic": (emp or {}).get("swift_bic"),
            "amount": amount,
            "currency": ccy,
        },
        "integrityStatement": (
            "A leg is CONFIRMED only with an independent external/bank attestation. "
            "On-chain confirmation of a self-issued token is NOT a fiat settlement and "
            "does not make funds customer-available. No customer-visibility is asserted "
            "off the KMIRROR/ETH leg."
        ),
        "legs": {},
        "variances": [],
        "overall": {},
    }

    # 1. Account reconciliation (internal account-of-record vs onboarding state)
    doc["legs"]["account_reconciliation"] = {
        "internal_account_of_record": (emp or {}).get("account_number"),
        "beneficiary_registered": bool(ben),
        "beneficiary_id": (ben or {}).get("beneficiary_id"),
        "kyc_status": (emp or {}).get("kyc_status"),
        "sanctions_status": (emp or {}).get("sanctions_status"),
        "bank_account_independently_verified": False,
        "status": "REGISTERED_NOT_BANK_VERIFIED",
        "note": "Account exists/onboarded in CRM; no independent Standard Bank "
        "account-existence/credit confirmation on file.",
    }

    # 2. Ledger reconciliation (KoreLedger internal entries)
    doc["legs"]["ledger_reconciliation"] = {
        "internal_settled_amount": recon.get("settled_amount"),
        "internal_outstanding_balance": recon.get("outstanding_balance"),
        "internal_source": recon_source,
        "status": "INTERNAL_ONLY" if not bank_attested else "MATCHED",
        "note": "Internal ledger entries only; reconciled against bank statement: "
        + ("YES" if bank_attested else "NO (no bank statement on file)"),
    }

    # 3. Nostro reconciliation
    doc["legs"]["nostro_reconciliation"] = {
        "nostro_movement_recorded": False,
        "correspondent_confirmation": None,
        "status": "NO_NOSTRO_MOVEMENT_ON_FILE",
        "note": "No correspondent/nostro debit-credit advice recorded for this leg.",
    }

    # 4. Credit line reconciliation
    doc["legs"]["credit_line_reconciliation"] = {
        "credit_line_drawn": None,
        "status": "NOT_APPLICABLE_OR_UNRECORDED",
        "note": "No credit-line drawdown recorded as the funding basis for this "
        "payroll leg.",
    }

    # 5. M1 token reconciliation
    doc["legs"]["m1_token_reconciliation"] = {
        "internal_available_m1": recon.get("available_m1"),
        "m1_backed_by_confirmed_fiat": bank_attested,
        "status": "M1_INTERNAL_UNCOLLATERALISED" if not bank_attested else "M1_BACKED",
        "note": (
            "M1 token figure equals the internal settled amount but is NOT backed "
            "by an independently confirmed fiat bank credit."
            if not bank_attested
            else "M1 backed by confirmed fiat."
        ),
    }

    # 6. KMIRROR / ETH leg — on-chain confirmed, fiat NOT settled
    doc["legs"]["kmirror_eth_leg"] = {
        "token": "KMIRROR (ERC-20, self-issued)",
        "contract": KMIRROR_CONTRACT,
        "on_chain_status": "CONFIRMED",
        "on_chain_meaning": "An on-chain transfer of the self-issued KMIRROR token "
        "confirmed on Ethereum. Verifiable on-chain.",
        "fiat_settlement_status": "NOT_SETTLED",
        "standard_bank_confirmation": "NONE",
        "customer_available": False,
        "note": "KMIRROR is issued by the operator. On-chain confirmation of a "
        "self-issued token is NOT equivalent to a fiat ZAR credit and does not make "
        "funds available at Standard Bank. This leg MUST NOT be used to assert "
        "customer-visible/spendable fiat.",
    }

    # Variances
    if internal_claimed_credit and not bank_attested:
        doc["variances"].append(
            {
                "type": "UNCONFIRMED_BANK_CREDIT",
                "severity": "HIGH",
                "internal_claimed_credit": internal_claimed_credit,
                "bank_confirmed_credit": 0,
                "delta": internal_claimed_credit,
                "currency": ccy,
                "detail": f"Internal record claims {recon_source} of "
                f"{internal_claimed_credit} {ccy} but no independent Standard Bank "
                f"attestation is on file. Resolve via real settlement + bank "
                f"confirmation (MT940/credit advice) before any customer-visible state.",
            }
        )
    doc["variances"].append(
        {
            "type": "ONCHAIN_VS_FIAT_NONEQUIVALENCE",
            "severity": "HIGH",
            "detail": "KMIRROR/ETH leg is on-chain confirmed but is not a fiat "
            "settlement; it cannot reconcile to or substitute for a Standard Bank "
            "fiat credit.",
        }
    )

    confirmed = sum(
        1
        for leg in doc["legs"].values()
        if str(leg.get("status", "")).startswith(("MATCHED", "M1_BACKED"))
    )
    doc["overall"] = {
        "fiat_settlement_confirmed_by_bank": bank_attested,
        "customer_visible_eligible": bank_attested,
        "confirmed_legs": confirmed,
        "total_legs": len(doc["legs"]),
        "open_variances": len(doc["variances"]),
        "determination": (
            (
                "CUSTOMER-VISIBLE NOT ELIGIBLE: no independent Standard Bank credit "
                "confirmation. On-chain KMIRROR confirmation does not satisfy fiat "
                "settlement. Resolve open variances via real settlement + bank attestation."
            )
            if not bank_attested
            else "Fiat settlement bank-confirmed; customer-visible eligible."
        ),
    }
    return doc


async def main():
    settlement = load_settlement_record()
    emp, ben = await load_db()
    doc = build(settlement, emp, ben)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, default=str)
    print("Wrote", OUT)
    print(json.dumps(doc["overall"], indent=2))


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
