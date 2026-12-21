import sys, json, subprocess

def get_envs(deploy, namespace="default"):
    r = subprocess.run(["kubectl","get","deploy",deploy,"-n",namespace,"-o","json"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return []
    d = json.loads(r.stdout)
    return d["spec"]["template"]["spec"]["containers"][0].get("env", [])

KEYWORDS = ["PNR","ARMING","GBCC","KORS","CONTROL","SERVICE_BUS","MCP_","LICK","SIGNING",
            "KORENET_API","KORENET_COMMS","SENTINEL","SOVEREIGN","PAYMENT","EVENT_BUS",
            "AZURE_SERVICE_BUS","GRAPH_","TEAMS_","GITHUB_","RUNBOOK","SETTLEMENT","ULL"]

deploys = [
    ("korenet-api","default"),
    ("arming-control-plane","default"),
    ("kors-gate","default"),
    ("gbcc","default"),
    ("mcp-control-plane","korenet-copilot"),
    ("mcp-eventbus","korenet-copilot"),
    ("mcp-korenet","korenet-copilot"),
    ("mcp-runbook-executor","korenet-copilot"),
]

for deploy, ns in deploys:
    envs = get_envs(deploy, ns)
    if not envs:
        print(f"\n[{ns}/{deploy}] NOT FOUND or no envs")
        continue
    print(f"\n[{ns}/{deploy}] ({len(envs)} env vars)")
    relevant = [e for e in envs if any(k in e.get("name","").upper() for k in KEYWORDS)]
    for e in relevant:
        val = e.get("value")
        if not val:
            vf = e.get("valueFrom", {})
            if "secretKeyRef" in vf:
                val = f"<secret:{vf['secretKeyRef']['name']}/{vf['secretKeyRef']['key']}>"
            elif "configMapKeyRef" in vf:
                val = f"<cm:{vf['configMapKeyRef']['name']}/{vf['configMapKeyRef']['key']}>"
        print(f"  {e['name']}={val}")
