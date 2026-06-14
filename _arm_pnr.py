import asyncio, asyncpg

async def arm():
    conn = await asyncpg.connect(host='korenetprog.postgres.database.azure.com', port=5432, user='bryanadmin', password='S!exy!@#12345', database='korenet_crm', ssl='require')
    row = await conn.fetchrow("SELECT * FROM crm_pnr_go_live_state LIMIT 1")
    if row:
        print(f"Current: {dict(row)}")
        rid = row['id']
        await conn.execute("UPDATE crm_pnr_go_live_state SET status='Armed', kill_switch_armed=false, updated_at=NOW() WHERE id=$1", rid)
    else:
        print("No row - inserting")
        await conn.execute("INSERT INTO crm_pnr_go_live_state (status, kill_switch_armed, correlation_id, source, updated_at) VALUES ('Armed', false, 'arm-local', 'manual', NOW())")
    row2 = await conn.fetchrow("SELECT * FROM crm_pnr_go_live_state LIMIT 1")
    print(f"After arm: {dict(row2)}")
    await conn.close()

asyncio.run(arm())
