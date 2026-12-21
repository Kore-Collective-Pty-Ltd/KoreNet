#!/usr/bin/env python3
"""
Fix korenet namespace ingress conflicts:
1. Delete korenet ns ingresses where the same host already has an ingress in default ns
   (removes duplicate host conflicts - lets default ns stubs handle HTTP)
2. Revert korenet ns ingresses where backend port was changed to 8080 but service
   doesn't actually have port 8080 → set to service's actual first port
"""

import subprocess, json, sys

def kubectl(*args, ns=None, check=False):
    cmd = ["C:\\Users\\BryanMaiden\\kubectl.exe"]
    if ns:
        cmd += ["-n", ns]
    cmd += list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return r.stdout.strip()

def get_ingresses(ns):
    out = kubectl("get", "ingress", "-o", "json", ns=ns)
    return json.loads(out)["items"]

def get_service_ports(svc_name, ns):
    """Return list of port numbers the service exposes."""
    out = kubectl("get", "service", svc_name, "-o", "json", ns=ns)
    if not out:
        return []
    try:
        svc = json.loads(out)
        ports = svc.get("spec", {}).get("ports", [])
        return [p["port"] for p in ports]
    except Exception:
        return []

def delete_ingress(name, ns):
    r = subprocess.run(
        ["C:\\Users\\BryanMaiden\\kubectl.exe", "-n", ns, "delete", "ingress", name],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return r.returncode == 0

def patch_ingress_port(name, ns, rules_json):
    """Patch ingress rules with updated backend ports."""
    patch = json.dumps({"spec": {"rules": rules_json}})
    r = subprocess.run(
        ["C:\\Users\\BryanMaiden\\kubectl.exe", "-n", ns, "patch", "ingress", name,
         "--type=merge", "-p", patch],
        capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return r.returncode == 0, r.stderr.strip()

print("[*] Loading default namespace ingresses...")
default_ingresses = get_ingresses("default")

# Build set of hosts that have ingresses in default namespace
default_hosts = set()
for ing in default_ingresses:
    for rule in ing.get("spec", {}).get("rules", []):
        if rule.get("host"):
            default_hosts.add(rule["host"])

print(f"[*] Default namespace has {len(default_hosts)} unique hosts")

print("[*] Loading korenet namespace ingresses...")
korenet_ingresses = get_ingresses("korenet")
print(f"[*] korenet namespace has {len(korenet_ingresses)} ingresses")

deleted = 0
reverted = 0
kept = 0
errors = 0
skipped = 0

print()
print("=== Phase 1: Delete korenet ns ingresses with duplicate hosts in default ns ===")

for ing in korenet_ingresses:
    name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", [])
    
    # Collect hosts in this ingress
    ing_hosts = [r.get("host", "") for r in rules if r.get("host")]
    
    # Check if ANY host in this ingress is also in default namespace
    dup_hosts = [h for h in ing_hosts if h in default_hosts]
    
    if not dup_hosts:
        continue  # No duplicates, skip to phase 2
    
    print(f"  [DELETE] korenet/{name} (hosts: {', '.join(dup_hosts)})")
    ok = delete_ingress(name, "korenet")
    if ok:
        deleted += 1
    else:
        print(f"    ERROR: failed to delete")
        errors += 1

print()
print(f"[*] Phase 1 complete: {deleted} deleted, {errors} errors")
print()

# Reload korenet ingresses (some were just deleted)
print("[*] Reloading korenet namespace ingresses after deletions...")
korenet_ingresses = get_ingresses("korenet")
print(f"[*] Remaining korenet ingresses: {len(korenet_ingresses)}")

print()
print("=== Phase 2: Revert port-8080 ingresses where service doesn't have port 8080 ===")

for ing in korenet_ingresses:
    name = ing["metadata"]["name"]
    rules = ing.get("spec", {}).get("rules", [])
    
    needs_patch = False
    new_rules = []
    
    for rule in rules:
        new_rule = json.loads(json.dumps(rule))  # deep copy
        paths = rule.get("http", {}).get("paths", [])
        new_paths = []
        
        for pi, path in enumerate(paths):
            backend = path.get("backend", {})
            svc = backend.get("service", {})
            svc_name = svc.get("name", "")
            port_obj = svc.get("port", {})
            current_port = port_obj.get("number")
            
            if current_port != 8080:
                new_paths.append(path)
                continue
            
            # Port is 8080 - check if service actually has port 8080
            if not svc_name:
                new_paths.append(path)
                continue
            
            svc_ports = get_service_ports(svc_name, "korenet")
            
            if 8080 in svc_ports:
                # Service has port 8080 - good
                new_paths.append(path)
                continue
            
            if not svc_ports:
                # Service doesn't exist or no ports
                new_paths.append(path)
                skipped += 1
                continue
            
            # Service exists but doesn't have port 8080 - revert to first available port
            actual_port = svc_ports[0]
            print(f"  [REVERT] korenet/{name} rule path[{pi}]: svc={svc_name}, 8080 -> {actual_port} (svc ports: {svc_ports})")
            
            new_path = json.loads(json.dumps(path))
            new_path["backend"]["service"]["port"]["number"] = actual_port
            new_paths.append(new_path)
            needs_patch = True
        
        new_rule["http"] = {"paths": new_paths}
        new_rules.append(new_rule)
    
    if needs_patch:
        ok, err = patch_ingress_port(name, "korenet", new_rules)
        if ok:
            reverted += 1
        else:
            print(f"    ERROR patching {name}: {err}")
            errors += 1

print()
print(f"[*] Phase 2 complete: {reverted} ingresses reverted, {skipped} skipped (service not found), {errors} errors")
print()
print(f"=== SUMMARY ===")
print(f"  Phase 1 (deleted duplicate-host korenet ingresses): {deleted}")
print(f"  Phase 2 (reverted bad port-8080 ingresses):         {reverted}")
print(f"  Errors: {errors}")
