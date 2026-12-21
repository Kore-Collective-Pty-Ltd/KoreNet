import subprocess, json

patches = [
    ("korenet-kore-orch",  {"app": "kore-orch"}),
    ("korenet-sentinel",   {"app": "sentinel-api"}),
]

for svc, new_selector in patches:
    # Get current svc
    r = subprocess.run(
        ["kubectl", "get", "svc", svc, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    if r.returncode != 0:
        print(f"[SKIP] {svc} not found: {r.stderr.strip()}")
        continue

    obj = json.loads(r.stdout)
    old_selector = obj["spec"]["selector"]
    obj["spec"]["selector"] = new_selector

    replace = subprocess.run(
        ["kubectl", "replace", "-f", "-"],
        input=json.dumps(obj),
        capture_output=True, text=True
    )
    if replace.returncode == 0:
        print(f"[OK] {svc}: {old_selector} -> {new_selector}")
    else:
        print(f"[FAIL] {svc}: {replace.stderr.strip()}")

# Verify
print("\n=== Endpoint verification ===")
for svc, _ in patches:
    ep = subprocess.run(
        ["kubectl", "get", "endpoints", svc, "-n", "default", "-o", "json"],
        capture_output=True, text=True
    )
    data = json.loads(ep.stdout)
    subsets = data.get("subsets", [])
    addrs = []
    for s in subsets:
        addrs.extend(s.get("addresses", []))
    status = f"{len(addrs)} endpoint(s) {'✓' if addrs else '✗ EMPTY'}"
    print(f"  {svc}: {status}")
    for a in addrs:
        print(f"    → {a.get('ip')} ({a.get('targetRef',{}).get('name','')})")
