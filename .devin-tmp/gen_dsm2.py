import json

names=[l.strip() for l in open('.devin-tmp/sa-korenet-names.txt') if l.strip()]

REQUIRED={
 "bank-onboarding":(2,2),"universal-settlement":(3,3),"korenet-umbrella-clearing-sa":(7,7),
 "korenet-umbrella-treasury-sa":(6,6),"korenet-umbrella-visibility-engine-sa":(10,10),
 "onboarding-portal":(10,10),"rails-provisioning":(2,2),"sentinel-live-monitor":(10,10),
 "cqo":(2,2),"licksovereign":(10,10),"omniview":(10,10),"gbcc":(10,10),"pay-recon":(10,10),
 "fnb-agent-node":(2,2),"fnb-bank-node":(2,2),"fnb-ledger-sync-worker":(1,1),
 "module-registry":(2,2),"korenet-api":(1,2),"korenet-umbrella-korenet-api":(1,2),
 "korenet-umbrella-ledger-core":(20,20),"korenet-umbrella-sentinel-ledger-finality":(1,1),
 "korenet-umbrella-sentinel":(1,1),"korenet-umbrella-watchdog":(1,1),
 "tenant-identity":(2,2),"tenant-provisioning":(2,2),"sre-monitoring":(2,2),
}
# known-zero (scaled down) entries recorded but not required
SCALED_ZERO={"umbrella-api","umbrella-dashboard","umbrella-evidence-worker","umbrella-pdf-renderer","umbrella-snapshotter","korenet-umbrella-pre-genesis-readiness"}

def comp(name):
    req = name in REQUIRED
    mn,mx = (0,0) if name in SCALED_ZERO else REQUIRED.get(name,(1,1))
    meta={"baselineSource":"live-inventory-2026-11-02"}
    if name in SCALED_ZERO: meta["scaledToZero"]=True
    if name in {"korenet-umbrella-banking","lickcli","cryptohostservice-module","korenet-umbrella-microsoftfabric-integration","fnb-qa-harness","korenet-umbrella-korechain-blockscout-frontend"}:
        meta["knownDegraded"]="see docs/mqsga/global-banking-discovery-gap-assessment-2026-11-02.md W2-W5"
    return {"Name":name,"Kind":"Deployment","Namespace":"korenet","MinReplicas":mn,"MaxReplicas":mx,"Required":req,"Metadata":meta}

components=[comp(n) for n in sorted(names)]
mani={"ManifestId":"dsm-cluster-sa-southafricanorth-korenet-v1","Scope":"Region","ScopeKey":"aks-korenet-banks-southafricanorth/korenet",
"Version":"1.0.0","IssuedAtUtc":"2026-11-02T00:00:00Z","IssuedBy":"Devin-DSM-authoring",
"Metadata":{"baselineNote":"authored from 2026-11-02 captured live inventory (pre-RBAC-loss); observedImage assertions deferred to v2"},
"Components":components}
open("config/desired-state/cluster-sa-southafricanorth.korenet.json","w").write(json.dumps(mani,indent=1))
print("korenet manifest:",len(components),"components,",len(REQUIRED),"required")

# global core seed
g=[("omega-engine","default",1,1),("omega10-autonomous-software-factory","default",2,2),
   ("omega10-self-healing","default",2,2),("omega20-config-drift-intelligence","default",2,2),
   ("omega30-recon-intelligence","default",2,2),("omega10-treasury-os","default",2,2),
   ("omega10-compliance-mesh","default",2,2),("omega10-enterprise-knowledge-graph","default",2,2),
   ("omega10-collective-intelligence","default",2,2),("omega10-settlement-intelligence","default",2,2)]
gcomps=[{"Name":n,"Kind":"Deployment","Namespace":ns,"MinReplicas":a,"MaxReplicas":b,"Required":True,"Metadata":{"baselineSource":"live-verify-2026-11-02"}} for n,ns,a,b in g]
gmani={"ManifestId":"dsm-global-core-v1","Scope":"Global","ScopeKey":"global",
"Version":"1.0.0","IssuedAtUtc":"2026-11-02T00:00:00Z","IssuedBy":"Devin-DSM-authoring",
"Metadata":{"baselineNote":"seed manifest — akskoreneet default-ns core; expand per-cluster in later versions"},
"Components":gcomps}
open("config/desired-state/global.core.json","w").write(json.dumps(gmani,indent=1))
print("global manifest:",len(gcomps),"components")
