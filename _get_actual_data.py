import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Connection comes from KORENET_SQL_CONNECTION_STRING (fail-closed in
# _sql_env.connect when unset) -- no hardcoded DSN/password.
# Azure SQL schema mapping: korenet (public) -> korenet; korenet_payments -> payments.


def main():
    c = connect(timeout=15)
    try:
        # Get all vaults
        rows = c.fetch("SELECT * FROM [korenet].[vaults]")
        print(f"Vaults ({len(rows)}):")
        for r in rows:
            print(dict(r))

        # Get cases
        cases = c.fetch("SELECT * FROM [payments].[cases]")
        print(f"\nPayment Cases ({len(cases)}):")
        for case in cases:
            print(dict(case))
    finally:
        c.close()


main()
