import asyncio, asyncpg, os

# W26 credential scrub: DSN must come from env / Key Vault — no literal fallback.
_PG = os.environ.get("KORENET_PG_CONNECTION_STRING") or os.environ.get(
    "KORENET_PG_DSN"
) or os.environ.get("KORENET_FABRIC_PG_DSN")
if not _PG:
    raise RuntimeError(
        "KORENET_PG_CONNECTION_STRING (or KORENET_PG_DSN / KORENET_FABRIC_PG_DSN) "
        "env var is required — no hardcoded DSN fallback permitted (W26)."
    )

async def c():
    conn = await asyncpg.connect(_PG)
    cols = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'nostro_accounts' ORDER BY ordinal_position")
    print([c["column_name"] for c in cols])
    cols2 = await conn.fetch("SELECT column_name FROM information_schema.columns WHERE table_name = 'linked_bank_accounts' ORDER BY ordinal_position")
    print([c["column_name"] for c in cols2])
    await conn.close()
asyncio.run(c())