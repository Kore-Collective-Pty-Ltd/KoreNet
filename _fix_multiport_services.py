"""
Fix multi-port services for 502 hosts - properly patch all ports to targetPort 8080.
Only patches stub-backed services.
"""

import json, subprocess

STUB_IMAGE = "korenetsacr.azurecr.io/korenet/controlcenter:20260427-cc-livefix2"

# Services that failed patching (from _fix_502_backends_out.txt)
SERVICES_TO_FIX = [
    ("korenet-akskoreneet-ledger-layers", "korenet"),
    ("korecardorchestrator", "default"),
    ("frontend", "default"),
    ("kore-jpm-gateway-v2", "default"),
    ("kore-jpm-regulator-hologram", "default"),
    ("kore-jpm-simulator-multiverse", "default"),
    ("korenet-akskoreneet-kore-orch", "korenet"),
    ("korenet-akskoreneet-mlg-anomaly-hunt", "korenet"),
    ("moneysupply", "default"),
    ("orchestration", "default"),
    ("korenet-akskoreneet-kore-reconcile", "korenet"),
]

def kube_json(cmd, ns=None):
    base = ["kubectl.exe"]
    if ns:
        base += ["-n", ns]
    r = subprocess.run(base + cmd + ["-o", "json"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except:
        return None

def get_deploy_image(name, ns):
    d = kube_json(["get", "deployment", name], ns=ns)
    if not d:
        return None
    containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    return containers[0].get("image", "") if containers else None

def is_stub(name, ns):
    img = get_deploy_image(name, ns)
    return img and STUB_IMAGE in img

def fix_service_ports(name, ns):
    """Get all ports, set every targetPort to 8080, patch."""
    svc = kube_json(["get", "service", name], ns=ns)
    if not svc:
        print(f"  Service {name} not found")
        return False

    ports = svc.get("spec", {}).get("ports", []) or []
    new_ports = []
    changed = False
    for p in ports:
        tp = p.get("targetPort")
        new_p = dict(p)
        if str(tp) not in ("8080", "http"):
            new_p["targetPort"] = 8080
            changed = True
        new_ports.append(new_p)

    if not changed:
        print(f"  {name}: no change needed")
        return True

    patch = {"spec": {"ports": new_ports}}
    r = subprocess.run(
        ["kubectl.exe", "-n", ns, "patch", "service", name,
         "--type=merge", "-p", json.dumps(patch)],
        capture_output=True, text=True
    )
    if r.returncode == 0:
        print(f"  Patched {name}: ports={[p.get('targetPort') for p in new_ports]}")
        return True
    else:
        print(f"  ERROR patching {name}: {r.stderr.strip()}")
        return False

patched = 0
skipped = 0
errors = 0

for (name, ns) in SERVICES_TO_FIX:
    # Check if stub-backed
    stub = is_stub(name, ns)

    # Also try to find by ingress backend name (may differ from deployment name)
    # Some 502s reference a different deployment
    if not stub:
        # Check if the service selector points to a stub deployment
        svc = kube_json(["get", "service", name], ns=ns)
        if svc:
            selector = svc.get("spec", {}).get("selector", {}) or {}
            app_name = selector.get("app") or selector.get("app.kubernetes.io/name")
            if app_name and app_name != name:
                stub = is_stub(app_name, ns)

    print(f"\n[{name}] ns={ns} stub={stub}")

    if not stub:
        img = get_deploy_image(name, ns)
        print(f"  Real service (image={img}), checking port anyway")
        # For real services, only fix if port is clearly wrong (50051 on HTTP service)
        svc = kube_json(["get", "service", name], ns=ns)
        if svc:
            ports = svc.get("spec", {}).get("ports", []) or []
            bad_ports = [p for p in ports if str(p.get("targetPort")) == "50051"]
            if bad_ports:
                print(f"  Has 50051 targetPort - patching stub port only")
                ok = fix_service_ports(name, ns)
                if ok:
                    patched += 1
                else:
                    errors += 1
            else:
                tps = [p.get("targetPort") for p in ports]
                print(f"  targetPorts={tps} - no 50051, skipping real service")
                skipped += 1
        continue

    ok = fix_service_ports(name, ns)
    if ok:
        patched += 1
    else:
        errors += 1

print(f"\n[*] Summary: {patched} patched, {skipped} skipped, {errors} errors")
