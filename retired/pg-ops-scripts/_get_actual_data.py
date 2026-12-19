<<<<<<< origin/main
import asyncio, asyncpg, os

# W26 credential scrub: no hardcoded DSN/password. Fail closed when unset.
BASE = os.environ.get("KORENET_PG_BASE_URL")
if not BASE:
    raise RuntimeError(
        "KORENET_PG_BASE_URL env var is required (postgres base DSN ending in '/') — "
        "no hardcoded DSN fallback permitted (W26)."
    )

async def main():
    p = await asyncpg.create_pool(dsn=BASE+"korenet", ssl="require", min_size=1, max_size=1, command_timeout=15)
    async with p.acquire() as c:
        # Get all vaults
        rows = await c.fetch('SELECT * FROM vaults')
        print(f"Vaults ({len(rows)}):")
        for r in rows:
            print(dict(r))
        
        # Get cases
        p2 = await asyncpg.create_pool(dsn=BASE+"korenet_payments", ssl="require", min_size=1, max_size=1, command_timeout=15)
        async with p2.acquire() as c2:
            cases = await c2.fetch('SELECT * FROM cases')
            print(f"\nPayment Cases ({len(cases)}):")
            for case in cases:
                print(dict(case))
        await p2.close()
    await p.close()

asyncio.run(main())
=======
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
        rows = c.fetch('SELECT * FROM [korenet].[vaults]')
        print(f"Vaults ({len(rows)}):")
        for r in rows:
            print(dict(r))

        # Get cases
        cases = c.fetch('SELECT * FROM [payments].[cases]')
        print(f"\nPayment Cases ({len(cases)}):")
        for case in cases:
            print(dict(case))
    finally:
        c.close()

main()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
