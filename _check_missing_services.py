#!/usr/bin/env python3
"""Find ingresses in default namespace that reference missing services."""
import subprocess, json

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip()

# Get all service names in default namespace
svc_out = run([KUBECTL, "get", "svc", "-n", "default", "-o", "jsonpath={.items[*].metadata.name}"])
services = set(svc_out.split())

# Get all ingresses in default namespace
ing_json = run([KUBECTL, "get", "ingress", "-n", "default", "-o", "json"])
ingresses = json.loads(ing_json)

missing = []
ok = []
for ing in ingresses["items"]:
    name = ing["metadata"]["name"]
    try:
        host = ing["spec"]["rules"][0]["host"]
        svc_name = ing["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["name"]
    except (KeyError, IndexError):
        continue
    
    if svc_name not in services:
        # Check if korenet- prefixed version exists
        prefixed = f"korenet-{svc_name}"
        if prefixed in services:
            missing.append((name, host, svc_name, prefixed, "HAS_PREFIXED"))
        else:
            missing.append((name, host, svc_name, "", "TRULY_MISSING"))
    else:
        ok.append((name, host, svc_name))

print(f"\n=== {len(missing)} ingresses with missing services ===")
for name, host, svc, prefixed, status in missing:
    if status == "HAS_PREFIXED":
        print(f"  FIX: {host}: svc '{svc}' -> use '{prefixed}'")
    else:
        print(f"  MISSING: {host}: svc '{svc}' (no korenet- prefix either)")

print(f"\n=== {len(ok)} ingresses OK ===")
