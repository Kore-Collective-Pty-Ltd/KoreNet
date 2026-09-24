"""
Fix ALL ingress backend ports that aren't 80 or 8080, across BOTH namespaces.
This is a comprehensive pass - doesn't care if service is stub or real.
Also identifies duplicate-host conflicts between namespaces.
"""
import json, subprocess

SAFE_PORTS = {80, 8080}

def kube_json(cmd, ns=None):
    base = ["kubectl.exe"]
    if ns:
        base += ["-n", ns]
    r = subprocess.run(base + cmd + ["-o", "json"], capture_output=True, text=True)
    if not r.stdout.strip():
        return None
    try:
        return json.loads(r.stdout)
    except:
        return None

print("[*] Loading all ingresses from both namespaces...")
all_ingresses = []
for ns in ["default", "korenet"]:
    data = kube_json(["get", "ingress", "--all-namespaces=false"], ns=ns)
    if data:
        for item in data.get("items", []):
            all_ingresses.append((ns, item))

print(f"  {len(all_ingresses)} ingresses")

# Find duplicate hosts
host_ingresses = {}
for ns, ing in all_ingresses:
    for rule in (ing.get("spec", {}).get("rules", []) or []):
        host = rule.get("host", "")
        if host:
            if host not in host_ingresses:
                host_ingresses[host] = []
            host_ingresses[host].append((ns, ing["metadata"]["name"]))

dupes = {h: v for h, v in host_ingresses.items() if len(v) > 1}
print(f"  {len(dupes)} hosts with duplicate ingress rules")

patched = 0
errors = 0

for ns, ing in all_ingresses:
    ing_name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", []) or []
    needs_patch = False
    new_rules = []

    for rule_idx, rule in enumerate(rules):
        http = rule.get("http", {}) or {}
        paths = http.get("paths", []) or []
        new_paths = []
        for path_idx, path in enumerate(paths):
            backend = path.get("backend", {}) or {}
            svc = backend.get("service", {}) or {}
            port_obj = svc.get("port", {}) or {}
            port_num = port_obj.get("number")
            if port_num and port_num not in SAFE_PORTS:
                print(f"  [{ns}/{ing_name}] rule[{rule_idx}] path[{path_idx}]: port {port_num} -> 8080")
                path = json.loads(json.dumps(path))
                path["backend"]["service"]["port"]["number"] = 8080
                needs_patch = True
            new_paths.append(path)
        rule = json.loads(json.dumps(rule))
        rule.setdefault("http", {})["paths"] = new_paths
        new_rules.append(rule)

    if needs_patch:
        patch = {"spec": {"rules": new_rules}}
        r = subprocess.run(
            ["kubectl.exe", "-n", ns, "patch", "ingress", ing_name,
             "--type=merge", "-p", json.dumps(patch)],
            capture_output=True, text=True
        )
        if r.returncode == 0:
            patched += 1
        else:
            print(f"    ERROR: {r.stderr.strip()[:100]}")
            errors += 1

print(f"\n[*] Results: {patched} ingresses patched, {errors} errors")
print(f"\n[*] Duplicate host ingresses:")
for host, ings in sorted(dupes.items())[:20]:
    print(f"  {host}:")
    for ns, name in ings:
        print(f"    {ns}/{name}")
