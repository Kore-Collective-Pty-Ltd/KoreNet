#!/usr/bin/env python3
"""Run nodedesk.ledger_sync for every active USETTL member via the node-desk
HTTP bridge — post-provisioning ledger/orchestrator sync sweep."""
import sys, json, datetime
sys.path.insert(0, r"C:\Code\KoreNetFinal\KoreNet")
from bulk_global_sovereign_provisioning import spawn_nodedesk, nd_tool, USETTL_JSON  # noqa: E402

PORT = 8797
registry = json.load(open(USETTL_JSON, encoding="utf-8"))
members = [m["bankNodeId"] for m in registry["members"] if m.get("membership") != "REVOKED"]

p = spawn_nodedesk(PORT)
results = []
try:
    for m in members:
        peer = "hsbc-uk" if m != "hsbc-uk" else "deutsche-bank"
        c, r = nd_tool(PORT, "nodedesk.ledger_sync", {
            "bankNodeId": m, "peerBankNodeId": peer,
            "syncReference": f"SYNC-{m.upper().replace('-','_')}-GLOBAL-PROVISION-20261127",
            "confirmationPhrase": f"CONFIRM LEDGER SYNC: {m}"})
        err = isinstance(r, dict) and r.get("isError")
        results.append({"member": m, "http": c, "ok": c == 200 and not err,
                        "resp": str(r)[:300]})
        print(f"[sync] {m} -> {c} {'OK' if c==200 and not err else str(r)[:120]}", flush=True)
finally:
    p.terminate()

out = f"member_ledger_sync_{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
json.dump({"results": results}, open(out, "w"), indent=2)
print("artifact:", out, "| ok:", sum(1 for x in results if x["ok"]), "/", len(results))
