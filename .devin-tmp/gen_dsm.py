import json

# Bank namespaces: agent-node names verified live 2026-11-02; edge set verified via helm list + get deploy
BANKS = [
 ("bank-absazajj","absa-agent-node",True), ("bank-afrczajj","african-bank-agent-node",False),
 ("bank-barcugkx","barclays-agent-node",False), ("bank-bidbzajj","bidvest-agent-node",True),
 ("bank-cablzajj","capitec-agent-node",True), ("bank-cbzazajj","tymebank-agent-node",False),
 ("bank-citiugka","citibank-uganda-agent-node",False), ("bank-dfcuugka","dfcu-uganda-agent-node",False),
 ("bank-disczajj","discovery-agent-node",False), ("bank-emlmzajj","eml-mutual-agent-node",False),
 ("bank-eqblugka","equity-uganda-agent-node",False), ("bank-firnzajj","rmb-agent-node",True),
 ("bank-gridzajj","grindrod-agent-node",False), ("bank-ithlzajj","ithala-agent-node",False),
 ("bank-iveszajj","investec-agent-node",True), ("bank-lisazajj","mercantile-agent-node",False),
 ("bank-nedszajj","nedbank-agent-node",True), ("bank-poskzajj","postbank-agent-node",False),
 ("bank-sarbzajp","sarb-agent-node",False), ("bank-sasfzajj","sasfin-agent-node",False),
 ("bank-sbicugkx","stanbic-uganda-agent-node",False), ("bank-sbzazajj","standardbank-agent-node",True),
 ("bank-scblzajj","standardchartered-agent-node",False), ("bank-slibzajj","stanlib-agent-node",False),
 ("bank-ubanzajj","ubank-agent-node",False), ("bank-ugbaugka","bank-of-uganda-agent-node",False),
 ("bank-sbswszmb","sbsw-agent-node",False),
]
EDGE = ["korenet-edge","korenet-edge-bank-server","korenet-edge-gateway"]

def comp(name, kind, ns, req, mn, mx, meta=None):
    c = {"Name":name,"Kind":kind,"Namespace":ns,"MinReplicas":mn,"MaxReplicas":mx,"Required":req,"Metadata":meta or {}}
    return c

components=[]
for ns,agent,edge in BANKS:
    components.append(comp(agent,"Deployment",ns,True,1,1,{"role":"bank-agent-node","baselineSource":"live-verify-2026-11-02"}))
    if edge:
        for e in EDGE:
            components.append(comp(e,"Deployment",ns,True,2,2,{"role":"edge","chart":"korenet-edge-7.7.8"}))
    else:
        components[-1]["Metadata"]["edgeDeployment"]="absent"
components.sort(key=lambda c:(c["Namespace"],c["Name"]))

mani={"ManifestId":"dsm-bank-cluster-sa-southafricanorth-v1","Scope":"Bank","ScopeKey":"aks-korenet-banks-southafricanorth",
"Version":"1.0.0","IssuedAtUtc":"2026-11-02T00:00:00Z","IssuedBy":"Devin-DSM-authoring",
"Metadata":{"baselineNote":"authored from 2026-11-02 captured live inventory (pre-RBAC-loss); edge absent flagged not drifted"},
"Components":components}
open("config/desired-state/cluster-sa-southafricanorth.banks.json","w").write(json.dumps(mani,indent=1))
print("banks.json components:",len(components))
