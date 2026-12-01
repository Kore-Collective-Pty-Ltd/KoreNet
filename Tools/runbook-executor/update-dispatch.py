import sys, json
sys.path.insert(0, "/app/Scripts/Scripts")
sys.path.insert(0, "/var/lib/runbook-executor/evidence/_pyfix")
import _sql_env
cs = _sql_env.try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
conn = _sql_env.connect(cs, timeout=25)
conn.autocommit = True
cur = conn.dict_cursor()
cur.execute("SELECT uetr, finality_state, rail_sync_state, metadata_json FROM railsync.canonical_payment WHERE uetr=%s", ("f466d88b-b8c6-4228-b253-ca96bb51d76b",))
r = cur.fetchone()
print("before:", dict(r) if r else None)
if r:
    meta = json.loads(r["metadata_json"] or "{}")
    meta["korenet_api_dispatch"] = {"surface": "api/nostro/50023258486/transfer", "transferId": "NSTT-E66FDBD1", "apiUetr": "48BC9613-9763-4D0C-B0F6-6612A47E6A39", "apiStatus": "INITIATED", "dispatchedAt": "2026-10-26T00:57:08Z"}
    cur.execute("UPDATE railsync.canonical_payment SET finality_state=%s, metadata_json=%s, updated_at=SYSUTCDATETIME(), updated_by=%s WHERE uetr=%s", ("INSTRUCTION_DISPATCHED", json.dumps(meta), "devin-omega777-authority", "f466d88b-b8c6-4228-b253-ca96bb51d76b"))
    cur.execute("SELECT finality_state FROM railsync.canonical_payment WHERE uetr=%s", ("f466d88b-b8c6-4228-b253-ca96bb51d76b",))
    print("after:", cur.fetchone())
conn.close()
