import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: CRM tables live in the [crm] schema (db/azure-sql/010_consolidated.sql).


def run():
    conn = connect()
    try:
        # Who are the VZ vault beneficiaries?
        for bid in [
            "26d758f5-7990-4006-8cbb-419460e400d7",
            "d266a974-be18-4778-828d-a21820b79dc2",
            "23e6541d-079a-42db-8d05-0183c75f2676",
        ]:
            rows = conn.fetch(
                "SELECT id, beneficiary_id, name, bank_name, bic, account_number, beneficiary_type, currency, country "
                "FROM [crm].[crm_beneficiaries] WHERE id = ?",
                bid,
            )
            for r in rows:
                print(
                    f"UUID:{r['id']}  BID:{r['beneficiary_id']}  Name:{r['name']}  Bank:{r['bank_name']}  BIC:{r['bic']}  AcctNum:{r['account_number']}  Type:{r['beneficiary_type']}  CCY:{r['currency']}  Country:{r['country']}"
                )
    finally:
        conn.close()


run()
