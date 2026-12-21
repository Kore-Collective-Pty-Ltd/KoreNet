import json, re
from collections import Counter

CONTEXT_REGION = {
    "aks-korenet-banks-southafricanorth": "southafricanorth",
    "aks-korenet-banks-westeurope": "westeurope",
    "aks-korenet-banks-ukwest": "ukwest",
    "aks-korenet-banks-canadacentral": "canadacentral",
    "aks-korenet-banks-eastus": "eastus",
    "aks-korenet-banks-australiasoutheast": "australiasoutheast",
    "aks-korenet-banks-eastasia": "eastasia",
    "aks-korenet-banks-japanwest": "japanwest",
    "aks-korenet-banks-southeastasia": "southeastasia",
    "aks-korenet-banks-uaenorth": "uaenorth",
    "akskoreneet": "eastus",
}
RUNBOOK15_NS = {"bank-sbicszmx","bank-sbicugkx","bank-barcugkx","bank-ugbaugka","bank-citiugka",
                "bank-dfcuugka","bank-eqblugka","bank-baghghac","bank-cbkekenx","bank-cbningla",
                "bank-cbetetaa","bank-ibklinbb","bank-rbisinbb","bank-bblbbddh","bank-sbpppkka"}
# live-verified anomaly: rmb-agent-node sits in bank-firnzajj carrying FNB's BIC
SKIP = {("aks-korenet-banks-southafricanorth", "bank-firnzajj", "rmb-agent-node")}

def parse(path):
    out = []
    for line in open(path, encoding="utf-8", errors="replace"):
        p = line.rstrip("\n").split("|", 3)
        if len(p) < 4:
            continue
        ctx, ns, dep, ej = p
        try:
            e = {x["name"]: x.get("value") for x in json.loads(ej)}
        except Exception:
            e = {}
        if not (e.get("KORENET_BANK_KEY") and e.get("KORENET_BANK_BIC")):
            continue
        out.append({"context": ctx, "namespace": ns, "deployment": dep,
                    "bank_key": e["KORENET_BANK_KEY"],
                    "slug": e.get("KORENET_BANK_SLUG") or "",
                    "bic": e["KORENET_BANK_BIC"],
                    "name": e.get("KORENET_BANK_NAME") or e.get("KORENET_BANK_SLUG") or dep,
                    "subscription": e.get("BANK_SERVICE_BUS_SUBSCRIPTION")})
    return out

def slugpart(d):
    if d["namespace"].startswith("bank-"):
        return d["namespace"][5:]
    s = re.sub(r"[^a-z0-9]+", "-", d["slug"].lower()).strip("-")
    return s or d["deployment"]

def keyslug(k):
    return re.sub(r"[^a-z0-9]+", "-", k.lower()).strip("-")

def base_row(d, region):
    return {
        "protocol": "korenet.bank-rail", "api_version": "v1",
        "enabled": True, "production_enabled": True,
        "endpoint_host": "api.korenet.cloud",
        "bank_id": d["bank_key"], "bank_name": d["name"],
        "bank_swift": d["bic"], "environment": "production",
        "region": region, "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "cluster": d["context"], "namespace": d["namespace"],
        "capabilities": ["OBSERVE_TRANSACTION","RETRIEVE_STATEMENT","RETRIEVE_BALANCE","ACKNOWLEDGE_EVENT","RECONCILE"],
        "schema_versions": ["rail.v1"],
        "credential_reference": None, "certificate_reference": None,
    }

deps = []
for path in [r"C:\Users\BRYANM~1\AppData\Local\Temp\envdump-sa.txt",
             r"C:\Users\BRYANM~1\AppData\Local\Temp\envdump-sa2.txt",
             r"C:\Users\BRYANM~1\AppData\Local\Temp\envdump.txt"]:
    deps += parse(path)

seen, uniq = set(), []
for d in deps:
    if (d["context"], d["namespace"], d["deployment"]) in SKIP:
        continue
    k = (d["context"], d["namespace"], d["deployment"], d["bank_key"])
    if k not in seen:
        seen.add(k); uniq.append(d)

calls, emitted = [], {}
def emit(d, nid, side, region):
    sig = (nid, d["bank_key"], d["bic"], side, d["namespace"], d["context"])
    if sig in emitted:
        return False
    emitted[sig] = True
    r = base_row(d, region); r["node_id"] = nid; r["node_side"] = side
    calls[-1]["rows"].append(r)
    return True

for d in uniq:
    region = CONTEXT_REGION[d["context"]]
    sp = slugpart(d)
    is_agent = bool(d["subscription"])
    canonical = (d["context"] == "aks-korenet-banks-southafricanorth"
                 and d["namespace"] in RUNBOOK15_NS
                 and d["deployment"] == "bank-" + sp)
    calls.append({"context": d["context"], "namespace": d["namespace"],
                  "deployment": d["deployment"], "bank_id": d["bank_key"],
                  "bank_swift": d["bic"], "rows": []})
    if canonical:
        emit(d, f"bankface.{sp}.production.{region}", "BANK_FACING", region)
        emit(d, f"korenet.bank-rail.{sp}.production.{region}", "KORENET", region)
        emit(d, f"edge.{sp}.production.{region}", "KORENET", region)
    elif is_agent:
        ks = keyslug(d["bank_key"])
        emit(d, f"bankface.{sp}.{ks}.production.{region}", "BANK_FACING", region)
        emit(d, f"korenet.bank-rail.{sp}.{ks}.production.{region}", "KORENET", region)
    # edge-* / no-subscription deps: skip (edge row already emitted for runbook15)

calls = [c for c in calls if c["rows"]]
all_ids = [r["node_id"] for c in calls for r in c["rows"]]
dup = [i for i, n in Counter(all_ids).items() if n > 1]
print("agent deps:", len(uniq), "calls:", len(calls), "rows:", len(all_ids))
print("node_id collisions:", dup)
with open(r"C:\Users\BryanMaiden\KoreNet-main\_tmp-flip-payload.json", "w") as f:
    json.dump(calls, f, indent=1)
print("distinct BICs:", len(set(c["bank_swift"] for c in calls)))
# verify runbook15 canonical bank_ids preserved
for c in calls:
    if c["namespace"] in RUNBOOK15_NS and c["deployment"].startswith("bank-"):
        print("CANON", c["namespace"], c["bank_id"], c["bank_swift"], [r["node_id"] for r in c["rows"]])
