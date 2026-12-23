import importlib.util, json, os, sys, urllib.request, uuid
spec = importlib.util.spec_from_file_location("h", "/app/Scripts/rb_bank_onboard_shadow_001.py")
h = importlib.util.module_from_spec(spec); spec.loader.exec_module(h)

IDS = ["RB-ONBOARD-SBICSZMX-001","RB-ONBOARD-SBICUGKX-001","RB-ONBOARD-BARCUGKX-001",
 "RB-ONBOARD-UGBAUGKA-001","RB-ONBOARD-CITIUGKA-001","RB-ONBOARD-DFCUUGKA-001",
 "RB-ONBOARD-EQBLUGKA-001","RB-ONBOARD-BAGHGHAC-001","RB-ONBOARD-CBKEKENX-001",
 "RB-ONBOARD-CBNINGLA-001","RB-ONBOARD-CBETETAA-001","RB-ONBOARD-IBKLINBB-001",
 "RB-ONBOARD-RBISINBB-001","RB-ONBOARD-BBLBBDDH-001","RB-ONBOARD-SBPPPKKA-001"]

endpoint = "http://rails-provisioning.korenet.svc:8080/api/rails/bank-agent-nodes"
key = os.environ.get("RAILS_PROVISIONING_SERVICE_KEY","")
assert key, "no service key"
results={}
for rid in IDS:
    bank = h.BANKS[rid]
    cid = str(uuid.uuid4())
    rows=[{
        "node_id": nid,
        "node_side": "BANK_FACING" if nid.startswith("bankface.") else "KORENET",
        "protocol": "korenet.bank-rail", "api_version": "v1",
        "enabled": True, "production_enabled": True,
        "endpoint_host": "api.korenet.cloud",
        "bank_id": bank.get("agentBankKey", bank["bankCode"].split("_")[0]),
        "bank_name": bank["legalName"], "bank_swift": bank["bic"],
        "environment": "production", "region": "southafricanorth",
        "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "cluster": os.environ.get("SA_BANK_AKS_CLUSTER_NAME", h.DEFAULT_CLUSTER_NAME),
        "namespace": bank["namespace"],
        "capabilities": ["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"],
        "schema_versions": ["rail.v1"],
        "credential_reference": None, "certificate_reference": None,
    } for nid in bank["nodeIds"]]
    body={"runbookId":rid,"correlationId":cid,"table":"railsync.bank_agent_node","rows":rows}
    req=urllib.request.Request(endpoint,data=json.dumps(body).encode(),
        headers={"Content-Type":"application/json","X-Service-Name":"runbook-executor","X-Service-Key":key},method="POST")
    try:
        with urllib.request.urlopen(req,timeout=60) as r:
            results[rid]=(r.status, r.read().decode()[:200])
    except Exception as e:
        results[rid]=("ERR", str(e)[:200])
    print(rid, results[rid][0], flush=True)
print("FLIP_DONE", json.dumps(results)[:2000])
