import json
import subprocess
import sys

NAME = sys.argv[1] if len(sys.argv) > 1 else "hummingbird"
NS = sys.argv[2] if len(sys.argv) > 2 else "default"
CTX = sys.argv[3] if len(sys.argv) > 3 else "akskoreneet"
# pinned: the shared kubeconfig's current-context drifts between clusters
KUBE = ["kubectl", "--context", CTX, "--request-timeout=60s"]


def kget(args):
    r = subprocess.run(KUBE + args, capture_output=True, text=True, shell=False)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)


d = kget(["get", "deploy", NAME, "-n", NS, "-o", "json"])
if not d:
    print(f"  deploy {NS}/{NAME} not found")
    sys.exit(0)

c = d["spec"]["template"]["spec"]["containers"][0]
blob = json.dumps(c.get("command", [])) + json.dumps(c.get("args", []))
spoof = any(s in blob for s in ("aW1wb3J0IHNvY2tldD", "dXNlIElPOjpTb2NrZXQ", "nc -l", "while true"))
print(f"  container : {c.get('name')}")
print(f"  image     : {c.get('image')}")
print(f"  spoofed   : {spoof}")
print(f"  ports     : {json.dumps(c.get('ports'))}")
print(f"  envFrom   : {json.dumps(c.get('envFrom'))}")
print(f"  env       : {[e.get('name') for e in (c.get('env') or [])]}")
print(f"  argocd    : {d['metadata'].get('annotations', {}).get('argocd.argoproj.io/tracking-id', '(unmanaged)')}")
print(f"  replicas  : {d['spec'].get('replicas')}  ready={d.get('status', {}).get('readyReplicas')}")

s = kget(["get", "svc", NAME, "-n", NS, "-o", "json"])
if s:
    for p in s["spec"].get("ports", []):
        print(f"  svc       : port={p.get('port')} targetPort={p.get('targetPort')}")

ing = kget(["get", "ingress", "-A", "-o", "json"]) or {"items": []}
for i in ing["items"]:
    for r in i["spec"].get("rules", []):
        for p in ((r.get("http") or {}).get("paths") or []):
            if p.get("backend", {}).get("service", {}).get("name") == NAME:
                print(f"  ingress   : {i['metadata']['namespace']}/{i['metadata']['name']}  host={r.get('host')}")
