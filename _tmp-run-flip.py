import json, os, urllib.request, uuid, sys

PAYLOAD = "/tmp/flip-payload.json"
ENDPOINT = "http://rails-provisioning.korenet.svc:8080/api/rails/bank-agent-nodes"
KEY = os.environ.get("RAILS_PROVISIONING_SERVICE_KEY", "")
assert KEY, "no service key"

calls = json.load(open(PAYLOAD))
results = {}
fails = []
for i, c in enumerate(calls):
    body = {"runbookId": f"RB-PROD-FLIP-GLOBAL-{i:04d}",
            "correlationId": str(uuid.uuid4()),
            "table": "railsync.bank_agent_node", "rows": c["rows"]}
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "X-Service-Name": "runbook-executor", "X-Service-Key": KEY},
        method="POST")
    tag = f"{c['context']}|{c['namespace']}|{c['deployment']}"
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            results[tag] = (r.status, r.read().decode()[:120])
    except Exception as e:
        results[tag] = ("ERR", str(e)[:200]); fails.append(tag)
    if (i + 1) % 25 == 0:
        print(f"progress {i+1}/{len(calls)} fails={len(fails)}", flush=True)

ok = sum(1 for v in results.values() if v[0] == 200)
print(f"DONE ok={ok} fail={len(fails)} total={len(calls)}")
for t in fails[:30]:
    print("FAIL", t, results[t])
json.dump(results, open("/tmp/flip-results.json", "w"), indent=1)
