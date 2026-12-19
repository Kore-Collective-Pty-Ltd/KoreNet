<<<<<<< origin/main
import os, asyncio, asyncpg, urllib.parse as up

raw = (
    os.environ.get("KORENET_CRM_PG_CONNECTION_STRING")
    or os.environ.get("CRM_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_CONNECTION_STRING")
    or ""
)


def to_url(r):
    r = r.strip()
    if r.startswith("postgres://") or r.startswith("postgresql://"):
        # force db name korenet_crm
        base = r.split("?")[0]
        parts = base.rsplit("/", 1)
        return parts[0] + "/korenet_crm"
    d = {}
    for part in r.split(";"):
        if "=" in part:
            k, val = part.split("=", 1)
            d[k.strip().lower()] = val.strip()
    user = d.get("username") or d.get("user") or d.get("uid")
    pw = d.get("password") or d.get("pwd")
    host = d.get("host") or d.get("server")
    port = d.get("port", "5432")
    return "postgresql://%s:%s@%s:%s/korenet_crm" % (up.quote(user), up.quote(pw), host, port)


async def main():
    if not raw:
        print("no CRM connection string env found")
        return
    try:
        c = await asyncpg.connect(to_url(raw), timeout=12, ssl="require")
        db = await c.fetchval("SELECT current_database()")
        print("connected db:", db)
        for t in ("crm_cases", "crm_case_events", "crm_contacts"):
            reg = await c.fetchval("SELECT to_regclass('public." + t + "')")
            print(t, "->", "EXISTS" if reg else "MISSING")
        try:
            print("crm_cases rows:", await c.fetchval("SELECT COUNT(*) FROM crm_cases"))
        except Exception as e:
            print("count err:", str(e)[:80])
        await c.close()
    except Exception as e:
        print("err:", str(e)[:160])


asyncio.run(main())
=======
import os, asyncio, asyncpg, urllib.parse as up

raw = (
    os.environ.get("KORENET_CRM_PG_CONNECTION_STRING")
    or os.environ.get("CRM_PG_CONNECTION_STRING")
    or os.environ.get("KORENET_PG_CONNECTION_STRING")
    or ""
)


def to_url(r):
    r = r.strip()
    if r.startswith("postgres://") or r.startswith("postgresql://"):
        # force db name korenet_crm
        base = r.split("?")[0]
        parts = base.rsplit("/", 1)
        return parts[0] + "/korenet_crm"
    d = {}
    for part in r.split(";"):
        if "=" in part:
            k, val = part.split("=", 1)
            d[k.strip().lower()] = val.strip()
    user = d.get("username") or d.get("user") or d.get("uid")
    pw = d.get("password") or d.get("pwd")
    host = d.get("host") or d.get("server")
    port = d.get("port", "5432")
    return "postgresql://%s:REDACTED_ROTATE@%s:%s/korenet_crm" % (up.quote(user), up.quote(pw), host, port)


async def main():
    if not raw:
        print("no CRM connection string env found")
        return
    try:
        c = await asyncpg.connect(to_url(raw), timeout=12, ssl="require")
        db = await c.fetchval("SELECT current_database()")
        print("connected db:", db)
        for t in ("crm_cases", "crm_case_events", "crm_contacts"):
            reg = await c.fetchval("SELECT to_regclass('public." + t + "')")
            print(t, "->", "EXISTS" if reg else "MISSING")
        try:
            print("crm_cases rows:", await c.fetchval("SELECT COUNT(*) FROM crm_cases"))
        except Exception as e:
            print("count err:", str(e)[:80])
        await c.close()
    except Exception as e:
        print("err:", str(e)[:160])


asyncio.run(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
