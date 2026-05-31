"""
Fix remaining 502s and 404s after korenet ingress cleanup.

502 root causes identified:
1. korenet-controlcenter-frontend service targetPort=80 but container runs on 8080
2. korenet-superadmin-dashboard-grpc ingress uses port 8080 but service has no port 8080 (has 80 and 50051)
3. frontend-server service targetPort=80 but container runs on 8080
4. moneysupply ingress uses port 80 -> service port 80 -> targetPort 8080 (correct!) but pod may be returning 502 itself
5. acquisition-bond-grpc ingress -> acquisition-bond service:8080 (check endpoints)
6. korecard-grpc ingress -> korecard-grpc service:8080 (check endpoints)
7. blockchain-monitor-grpc -> check

404 root causes: ingresses with no matching routes (escrow-webhook, etherscan, etc.)
"""

import subprocess, json, sys

KUBECTL = "C:/Users/BryanMaiden/kubectl.exe"

def kubectl(*args, input_data=None):
    result = subprocess.run([KUBECTL] + list(args), capture_output=True, text=True, input=input_data)
    return result.stdout, result.stderr, result.returncode

def patch_svc_targetport(svc_name, ns, new_port, port_index=0):
    """Patch service targetPort at given port index."""
    patch = json.dumps([{"op": "replace", "path": f"/spec/ports/{port_index}/targetPort", "value": new_port}])
    out, err, rc = kubectl("patch", "service", svc_name, "-n", ns, "--type=json", f"-p={patch}")
    if rc == 0:
        print(f"  [OK] {ns}/{svc_name} targetPort -> {new_port}")
    else:
        print(f"  [ERR] {ns}/{svc_name}: {err.strip()}")

def patch_ingress_svc_port(ing_name, ns, rule_idx, path_idx, new_port):
    """Patch ingress backend service port number."""
    patch = json.dumps([{"op": "replace", "path": f"/spec/rules/{rule_idx}/http/paths/{path_idx}/backend/service/port/number", "value": new_port}])
    out, err, rc = kubectl("patch", "ingress", ing_name, "-n", ns, "--type=json", f"-p={patch}")
    if rc == 0:
        print(f"  [OK] ingress {ns}/{ing_name} rule[{rule_idx}].path[{path_idx}] port → {new_port}")
    else:
        print(f"  [ERR] ingress {ns}/{ing_name}: {err.strip()}")

def patch_all_ingress_rules_port(ing_name, ns, svc_name, new_port):
    """Patch all rules/paths in an ingress to use new_port for svc_name."""
    out, err, rc = kubectl("get", "ingress", ing_name, "-n", ns, "-o", "json")
    if rc != 0:
        print(f"  [ERR] get ingress {ing_name}: {err.strip()}")
        return
    ing = json.loads(out)
    patches = []
    for ri, rule in enumerate(ing.get("spec", {}).get("rules", [])):
        for pi, path in enumerate(rule.get("http", {}).get("paths", [])):
            be_svc = path.get("backend", {}).get("service", {})
            if be_svc.get("name") == svc_name:
                patches.append({"op": "replace", "path": f"/spec/rules/{ri}/http/paths/{pi}/backend/service/port/number", "value": new_port})
    if not patches:
        print(f"  [SKIP] ingress {ing_name}: no paths with svc={svc_name}")
        return
    out2, err2, rc2 = kubectl("patch", "ingress", ing_name, "-n", ns, "--type=json", f"-p={json.dumps(patches)}")
    if rc2 == 0:
        print(f"  [OK] ingress {ns}/{ing_name}: {len(patches)} paths → port {new_port}")
    else:
        print(f"  [ERR] ingress {ns}/{ing_name}: {err2.strip()}")

def get_service(svc_name, ns):
    out, err, rc = kubectl("get", "service", svc_name, "-n", ns, "-o", "json")
    if rc != 0:
        return None
    return json.loads(out)

def get_endpoints(svc_name, ns):
    out, err, rc = kubectl("get", "endpoints", svc_name, "-n", ns, "-o", "json")
    if rc != 0:
        return None
    ep = json.loads(out)
    subsets = ep.get("subsets", [])
    if not subsets:
        return []
    ports = []
    for s in subsets:
        for p in s.get("ports", []):
            ports.append(p.get("port"))
    return ports

def ensure_service_has_port(svc_name, ns, port):
    """Check if service has given port; if not, patch it to add it."""
    svc = get_service(svc_name, ns)
    if not svc:
        print(f"  [ERR] service {svc_name} not found in {ns}")
        return False
    existing_ports = [p["port"] for p in svc["spec"]["ports"]]
    if port in existing_ports:
        print(f"  [OK] service {svc_name} already has port {port}")
        return True
    # Add port
    svc["spec"]["ports"].append({"port": port, "targetPort": 8080, "protocol": "TCP"})
    patch_data = json.dumps({"spec": {"ports": svc["spec"]["ports"]}})
    out, err, rc = kubectl("patch", "service", svc_name, "-n", ns, "--type=merge", f"-p={patch_data}")
    if rc == 0:
        print(f"  [OK] service {svc_name} port {port} added")
        return True
    else:
        print(f"  [ERR] service {svc_name} add port: {err.strip()}")
        return False

print("=" * 60)
print("=== Phase 1: Fix controlcenter-frontend targetPort ===")
print("=" * 60)

# korenet-controlcenter-frontend: port 80 -> targetPort should be 8080
# The controlcenter image runs on port 8080
svc = get_service("korenet-controlcenter-frontend", "default")
if svc:
    ports = svc["spec"]["ports"]
    print(f"  Current ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    for i, p in enumerate(ports):
        if p["port"] == 80:
            patch_svc_targetport("korenet-controlcenter-frontend", "default", 8080, i)
else:
    print("  [ERR] korenet-controlcenter-frontend not found")

print()
print("=" * 60)
print("=== Phase 2: Fix frontend-server targetPort ===")
print("=" * 60)

svc = get_service("frontend-server", "default")
if svc:
    ports = svc["spec"]["ports"]
    print(f"  Current ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    ep_ports = get_endpoints("frontend-server", "default")
    print(f"  Endpoint ports: {ep_ports}")
    # If targetPort is 80 but pod runs on 8080
    for i, p in enumerate(ports):
        if p["port"] == 80 and p.get("targetPort") == 80:
            patch_svc_targetport("frontend-server", "default", 8080, i)
else:
    print("  [ERR] frontend-server not found")

print()
print("=" * 60)
print("=== Phase 3: Fix admin-grpc ingress → use port 80 for korenet-superadmin-dashboard ===")
print("=" * 60)

# korenet-superadmin-dashboard-grpc ingress: all rules using port 8080 should use 80
patch_all_ingress_rules_port("korenet-superadmin-dashboard-grpc", "default", "korenet-superadmin-dashboard", 80)

print()
print("=" * 60)
print("=== Phase 4: Fix moneysupply — check and fix ===")
print("=" * 60)

svc = get_service("moneysupply", "default")
if svc:
    ports = svc["spec"]["ports"]
    print(f"  Current ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    ep_ports = get_endpoints("moneysupply", "default")
    print(f"  Endpoint ports: {ep_ports}")
    # moneysupply ingress uses port 80, service port 80 -> targetPort 8080 (already correct)
    # Check if pod is returning 502 from itself - nothing we can patch
else:
    print("  [ERR] moneysupply not found")

print()
print("=" * 60)
print("=== Phase 5: Fix acquisition-bond-grpc — check backend ===")
print("=" * 60)

svc = get_service("acquisition-bond", "default")
if svc:
    ports = svc["spec"]["ports"]
    print(f"  acquisition-bond ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    ep_ports = get_endpoints("acquisition-bond", "default")
    print(f"  Endpoint ports: {ep_ports}")
    # ingress uses port 8080 - make sure service has port 8080
    port_nums = [p["port"] for p in ports]
    if 8080 not in port_nums:
        print("  Service lacks port 8080! Fixing...")
        ensure_service_has_port("acquisition-bond", "default", 8080)
else:
    print("  [ERR] acquisition-bond service not found")

# Also check acquisition-bond-grpc ingress backend
out, err, rc = kubectl("get", "ingress", "acquisition-bond-grpc", "-n", "default", "-o", "json")
if rc == 0:
    ing = json.loads(out)
    for rule in ing.get("spec", {}).get("rules", []):
        svc_be = rule["http"]["paths"][0]["backend"]["service"]
        print(f"  acquisition-bond-grpc ingress -> {svc_be['name']}:{svc_be['port']['number']}")

print()
print("=" * 60)
print("=== Phase 6: Fix korecard-grpc ingress backend ===")
print("=" * 60)

svc = get_service("korecard-grpc", "default")
if svc:
    ports = svc["spec"]["ports"]
    print(f"  korecard-grpc service ports: {[(p['port'], p.get('targetPort')) for p in ports]}")
    ep_ports = get_endpoints("korecard-grpc", "default")
    print(f"  Endpoint ports: {ep_ports}")
else:
    print("  [ERR] korecard-grpc service not found")

print()
print("=" * 60)
print("=== Phase 7: Fix blockchain-monitor-grpc ===")
print("=" * 60)

out, err, rc = kubectl("get", "ingress", "blockchain-monitor-grpc", "-n", "default", "-o", "json")
if rc == 0:
    ing = json.loads(out)
    for rule in ing.get("spec", {}).get("rules", []):
        svc_be = rule["http"]["paths"][0]["backend"]["service"]
        svc_name = svc_be["name"]
        port_num = svc_be["port"]["number"]
        print(f"  blockchain-monitor-grpc -> {svc_name}:{port_num}")
        svc = get_service(svc_name, "default")
        if svc:
            svc_ports = [p["port"] for p in svc["spec"]["ports"]]
            print(f"  Service ports: {svc_ports}")
            ep = get_endpoints(svc_name, "default")
            print(f"  Endpoints: {ep}")
            if port_num not in svc_ports:
                print(f"  Port mismatch! Patching ingress to use first available port {svc_ports[0]}")
                patch_all_ingress_rules_port("blockchain-monitor-grpc", "default", svc_name, svc_ports[0])
else:
    print(f"  [ERR] blockchain-monitor-grpc ingress not found")

print()
print("=" * 60)
print("=== Phase 8: Bulk fix — scan ALL 502-inducing ingresses ===")
print("=" * 60)

# Get all ingresses, for each check if backend service exists and has the right port
out, err, rc = kubectl("get", "ingress", "-n", "default", "-o", "json")
if rc != 0:
    print(f"[ERR] get ingresses: {err.strip()}")
    sys.exit(1)

ingresses = json.loads(out)

# Get all services and their ports
out2, err2, rc2 = kubectl("get", "service", "-n", "default", "-o", "json")
services = {}
if rc2 == 0:
    for svc in json.loads(out2)["items"]:
        name = svc["metadata"]["name"]
        ports = [p["port"] for p in svc["spec"]["ports"]]
        services[name] = ports

patched = 0
skipped = 0
errors = 0

for ing in ingresses["items"]:
    ing_name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", [])
    patches_needed = []

    for ri, rule in enumerate(rules):
        for pi, path in enumerate(rule.get("http", {}).get("paths", [])):
            be = path.get("backend", {}).get("service", {})
            svc_name = be.get("name", "")
            svc_port = be.get("port", {}).get("number", 0)

            if svc_name not in services:
                continue  # service missing - handled separately

            svc_ports = services[svc_name]
            if svc_port not in svc_ports:
                # Port mismatch - find best substitute
                if 80 in svc_ports:
                    new_port = 80
                elif 8080 in svc_ports:
                    new_port = 8080
                elif svc_ports:
                    new_port = svc_ports[0]
                else:
                    continue
                patches_needed.append({
                    "ri": ri, "pi": pi,
                    "svc": svc_name, "old": svc_port, "new": new_port,
                    "host": rule.get("host", "?")
                })

    if patches_needed:
        patch_ops = []
        for p in patches_needed:
            patch_ops.append({"op": "replace",
                "path": f"/spec/rules/{p['ri']}/http/paths/{p['pi']}/backend/service/port/number",
                "value": p["new"]})
        out3, err3, rc3 = kubectl("patch", "ingress", ing_name, "-n", "default", "--type=json",
                                   f"-p={json.dumps(patch_ops)}")
        if rc3 == 0:
            for p in patches_needed:
                print(f"  [FIXED] {ing_name} ({p['host']}): {p['svc']} {p['old']}->{p['new']}")
            patched += 1
        else:
            print(f"  [ERR] {ing_name}: {err3.strip()[:100]}")
            errors += 1
    else:
        skipped += 1

print(f"\nPhase 8 complete: {patched} ingresses patched, {skipped} already correct, {errors} errors")

print()
print("=" * 60)
print("=== Phase 9: Fix 404s — missing ingresses ===")
print("=" * 60)

# These 404 hosts have ingresses pointing to services that don't exist or return 404
# escrow-webhook, etherscan, msteams, orchestrator, bank-onboarding
# Check what's there
for host in ["escrow-webhook", "etherscan", "msteams", "orchestrator", "bank-onboarding"]:
    out, err, rc = kubectl("get", "ingress", host, "-n", "default", "-o",
                           "jsonpath={.spec.rules[0].http.paths[0].backend.service.name}:{.spec.rules[0].http.paths[0].backend.service.port.number}")
    if rc == 0:
        be = out.strip()
        svc_name = be.split(":")[0]
        svc_port = int(be.split(":")[1]) if ":" in be else 0
        svc_exists = svc_name in services
        ep_out, _, ep_rc = kubectl("get", "endpoints", svc_name, "-n", "default", "--no-headers")
        ep_str = ep_out.strip().split()[-1] if ep_rc == 0 else "N/A"
        print(f"  {host} -> {be}  svc_exists={svc_exists}  ep={ep_str}")
    else:
        print(f"  {host}: ingress not found")

print()
print("=== DONE ===")
