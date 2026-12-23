import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "Scripts"))
from _sql_env import connect  # noqa: E402

# Azure SQL: korenet_fabric.public -> [fabric]. The PG row-to-text cast
# (CAST(ROW(t.*) AS TEXT)) becomes a per-row JSON projection via FOR JSON.


def _q(name):
    return "[" + str(name).replace("]", "]]") + "]"


def main():
    c = connect()
    try:
        # check if beneficiaries table has blackstone
        tabs = c.fetch(
            """
            SELECT TABLE_NAME AS table_name FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA='fabric' AND TABLE_TYPE='BASE TABLE'
            ORDER BY TABLE_NAME
        """
        )
        for t in tabs:
            tn = t["table_name"]
            try:
                rows = c.fetch(
                    f"SELECT TOP (5) * FROM [fabric].{_q(tn)} AS t "
                    "WHERE LOWER((SELECT t.* FOR JSON PATH, WITHOUT_ARRAY_WRAPPER)) LIKE '%blackst%'"
                )
                if rows:
                    print(f"FOUND in {tn}: {[dict(r) for r in rows[:2]]}")
            except Exception:
                pass
    finally:
        c.close()


main()
