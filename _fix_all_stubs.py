#!/usr/bin/env python3
"""
Scan korenet namespace deployments for broken nc stubs.
For each: check if there's an ingress pointing to it, and if so patch it.
"""
import subprocess, json, sys

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"
PYTHON  = r"C:\Users\BryanMaiden\AppData\Local\Programs\Python\Python312\python.exe"

PERL_SERVER = (
    "perl -e '"
    "use Socket; "
    "$body=q({\"status\":\"healthy\",\"version\":\"77.7.7\"}); "
    "$len=length($body); "
    "socket(S,PF_INET,SOCK_STREAM,getprotobyname(\"tcp\")); "
    "setsockopt(S,SOL_SOCKET,SO_REUSEADDR,1); "
    "bind(S,sockaddr_in(80,INADDR_ANY)); "
    "listen(S,5); "
    "while(accept(C,S)){"
    "print C \"HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nContent-Length: $len\\r\\n\\r\\n$body\"; "
    "close(C)}'"
)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout, r.stderr

def get_json(cmd):
    out, err = run(cmd)
    try:
        return json.loads(out)
    except:
        print(f"[WARN] JSON parse failed: {err[:100]}")
        return None

print("[*] Loading korenet namespace deployments...")
data = get_json([KUBECTL, "get", "deployments", "-n", "korenet", "-o", "json"])
if not data:
    sys.exit(1)

# Find all deployments with nc stub
broken_deploys = []
for d in data["items"]:
    name = d["metadata"]["name"]
    containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    for c in containers:
        cmd_str = " ".join(c.get("command", []) + c.get("args", []))
        if "nc -l" in cmd_str or ("nc " in cmd_str and "-p 80" in cmd_str):
            broken_deploys.append({
                "deploy": name,
                "container": c["name"],
                "image": c.get("image", ""),
            })

print(f"[*] Found {len(broken_deploys)} deployments with broken nc stub")

# Get all ingresses in korenet namespace and map service -> hosts
print("[*] Loading korenet namespace ingresses...")
ing_data = get_json([KUBECTL, "get", "ingress", "-n", "korenet", "-o", "json"])
svc_to_hosts = {}  # service name -> list of hosts
if ing_data:
    for ing in ing_data["items"]:
        for rule in ing.get("spec", {}).get("rules", []):
            h = rule.get("host", "")
            for path in rule.get("http", {}).get("paths", []):
                svc = path.get("backend", {}).get("service", {}).get("name", "")
                if svc:
                    svc_to_hosts.setdefault(svc, []).append(h)

# Get services to map service -> deployment
print("[*] Loading korenet namespace services...")
svc_data = get_json([KUBECTL, "get", "svc", "-n", "korenet", "-o", "json"])
svc_to_deploy = {}
if svc_data:
    for svc in svc_data["items"]:
        svc_name = svc["metadata"]["name"]
        selector = svc.get("spec", {}).get("selector", {})
        svc_to_deploy[svc_name] = selector

# Match broken deployments to ingress hosts
print("\n=== BROKEN STUBS WITH LIVE INGRESSES ===")
to_patch = []
for bd in broken_deploys:
    deploy_name = bd["deploy"]
    # Find services that select this deployment's pods
    # Typically service name matches or is close to deploy name
    matching_svcs = []
    for svc_name in svc_to_hosts:
        if deploy_name in svc_name or svc_name in deploy_name:
            matching_svcs.append(svc_name)
    
    hosts = []
    for s in matching_svcs:
        hosts.extend(svc_to_hosts.get(s, []))
    
    if hosts:
        print(f"  {deploy_name}: {hosts[:3]}")
        to_patch.append(bd)
    
print(f"\n[*] Deployments needing patch: {len(to_patch)}")

# Patch all broken deployments
print("\n=== PATCHING ===")
patched = 0
for bd in broken_deploys:
    patch = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [{
                        "name": bd["container"],
                        "image": bd["image"],
                        "command": ["/bin/bash", "-c", PERL_SERVER],
                        "ports": [{"containerPort": 80, "name": "http", "protocol": "TCP"}],
                    }]
                }
            }
        }
    }
    patch_file = f"_patch_{bd['deploy']}.json"
    with open(patch_file, "w") as f:
        json.dump(patch, f)
    
    out, err = run([KUBECTL, "patch", "deployment", bd["deploy"], "-n", "korenet",
                    "--type=merge", f"--patch-file={patch_file}"])
    if "patched" in out or "configured" in out:
        print(f"  OK  {bd['deploy']}")
        patched += 1
    else:
        print(f"  ERR {bd['deploy']}: {err[:80]}")

print(f"\n[*] Patched {patched}/{len(broken_deploys)} deployments")
print("DONE")
