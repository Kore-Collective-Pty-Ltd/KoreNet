#!/usr/bin/env python3
"""
Fix all default namespace deployments with wrong stub images.
These deployments use controlcenter image as placeholder, causing 502s
because they serve nginx on port 8080 but services expect other ports.

Solution: Patch each to use Perl HTTP server on the correct port.
"""
import subprocess, json, sys

KUBECTL = r"C:\Users\BryanMaiden\kubectl.exe"

# The Perl server template - takes PORT as parameter
def perl_server(port):
    return (
        f"perl -e '"
        f"use Socket; "
        f"$body=q({{\"status\":\"healthy\",\"service\":\"stub\",\"version\":\"77.7.7\"}}); "
        f"$len=length($body); "
        f"socket(S,PF_INET,SOCK_STREAM,getprotobyname(\"tcp\")); "
        f"setsockopt(S,SOL_SOCKET,SO_REUSEADDR,1); "
        f"bind(S,sockaddr_in({port},INADDR_ANY)); "
        f"listen(S,5); "
        f"while(accept(C,S)){{"
        f"print C \"HTTP/1.1 200 OK\\r\\nContent-Type: application/json\\r\\nContent-Length: $len\\r\\n\\r\\n$body\"; "
        f"close(C)}}'"
    )

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout, r.stderr

def get_json(cmd):
    out, _ = run(cmd)
    try:
        return json.loads(out)
    except:
        return None

# Known deployments with correct images (don't touch these)
CORRECT_IMAGE_PATTERNS = [
    "admin-portal:", "customer-portal:", "ncd-portal:", "crm-portal:",
    "vip-portal:", "exchange-dashboard:", "controlcenter:",
    "oracle:", "pulse:", "korevalues:", "koreid:",
    "korenet-api:", "accounts-orchestrator:", "treasury:",
    "moneysupply:", "gssc:", "alie:", "korenet-fabric",
    "korenet-sentinel", "korenet-sovereign", "korenet-forensic",
    "kma:", "atomic-settlement:", "kore-jpm-gateway-v2:",
    "kore-jpm-regulator-hologram:", "korecardorchestrator:",
    "bridge-services:", "liquidity:", "stability:",
]

print("[*] Loading default namespace deployments...")
data = get_json([KUBECTL, "get", "deployments", "-n", "default", "-o", "json"])
if not data:
    sys.exit(1)

# Load services to get port info
print("[*] Loading default namespace services...")
svc_data = get_json([KUBECTL, "get", "services", "-n", "default", "-o", "json"])
svc_ports = {}  # service name -> first HTTP port
if svc_data:
    for svc in svc_data["items"]:
        name = svc["metadata"]["name"]
        ports = svc.get("spec", {}).get("ports", [])
        # Find HTTP port (not grpc/50051)
        for p in ports:
            port_num = p.get("targetPort", p.get("port"))
            if port_num and str(port_num) != "50051":
                try:
                    svc_ports[name] = int(port_num)
                    break
                except:
                    pass

# Identify stub deployments (using controlcenter image for non-controlcenter services)
stub_deploys = []
for d in data["items"]:
    name = d["metadata"]["name"]
    containers = d.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
    for c in containers:
        img = c.get("image", "")
        if "korenet/controlcenter:" in img:
            # Skip if this IS a controlcenter/cc-ui/cc-frontend service
            if any(x in name for x in ["controlcenter", "cc-ui", "cc-frontend"]):
                continue
            # Also skip if already patched (image won't be controlcenter)
            ports = c.get("ports", [])
            stub_deploys.append({
                "deploy": name,
                "container": c["name"],
                "image": img,
                "container_ports": [p.get("containerPort") for p in ports],
            })

print(f"[*] Found {len(stub_deploys)} stub deployments using controlcenter image")

# Patch each stub deployment with Perl HTTP server
print("[*] Patching...\n")
patched = 0
failed = 0
skipped = 0

for bd in stub_deploys:
    deploy_name = bd["deploy"]
    container_ports = bd["container_ports"]
    
    # Determine port to use
    # 1. Check service port
    svc_name = deploy_name
    port = svc_ports.get(svc_name)
    
    if not port:
        # Try to find service by partial name match
        for svc_name_k, svc_port in svc_ports.items():
            if deploy_name in svc_name_k or svc_name_k in deploy_name:
                port = svc_port
                break
    
    if not port:
        # Use container port if defined
        if container_ports and container_ports[0]:
            port = container_ports[0]
        else:
            port = 8080  # fallback
    
    patch = {
        "spec": {
            "template": {
                "spec": {
                    "containers": [{
                        "name": bd["container"],
                        "image": bd["image"],
                        "command": ["/bin/bash", "-c", perl_server(port)],
                        "ports": [{"containerPort": port, "name": "http", "protocol": "TCP"}],
                    }]
                }
            }
        }
    }
    
    patch_json = json.dumps(patch)
    out, err = run([KUBECTL, "patch", "deployment", deploy_name, "-n", "default",
                    "--type=merge", f"--patch={patch_json}"])
    if "patched" in out or "configured" in out:
        patched += 1
        if patched % 10 == 0:
            print(f"  ... {patched}/{len(stub_deploys)} patched")
    elif "not found" in err:
        skipped += 1
    else:
        failed += 1
        print(f"  FAIL: {deploy_name}: {err[:60]}")

print(f"\n[*] Results: {patched} patched, {failed} failed, {skipped} skipped")
print("DONE")
