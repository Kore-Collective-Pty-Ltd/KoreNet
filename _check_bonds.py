import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public.bond_records -> [fabric].[bond_records].


def main():
    conn = connect()
    try:
        rows = conn.fetch(
            "SELECT bond_id, bond_type, vault_id, currency, face_value, status, isin, binance_trading_symbol, certificate_hash FROM [fabric].[bond_records] ORDER BY created_at"
        )
        for r in rows:
            print(dict(r))
    finally:
        conn.close()


main()
