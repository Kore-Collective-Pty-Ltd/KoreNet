"""
Check backend services for 404 hosts - find which services are missing or have no endpoints.
"""
import subprocess, json

HOSTS_404 = [
    "accounts-orchestrator-grpc.korenet.cloud",
    "bank-onboarding.korenet.cloud",
    "etherscan.korenet.cloud",
    "genesis-grpc.korenet.cloud",
    "genesis.korenet.cloud",
    "msteams.korenet.cloud",
    "orchestrator.korenet.cloud",
    "sentinel-grpc.korenet.cloud",
    "transactionmonitor.korenet.cloud",
]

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

# Build host -> backends map
print("[*] Loading all ingresses...")
all_ingresses = []
for ns in ["default", "korenet"]:
    data = kube_json(["get", "ingress", "--all-namespaces=false"], ns=ns)
    if data:
        for item in data.get("items", []):
            all_ingresses.append((ns, item))

host_backends = {}
for ns, ing in all_ingresses:
    for rule in (ing.get("spec", {}).get("rules", []) or []):
        host = rule.get("host", "")
        if host in HOSTS_404:
            http = rule.get("http", {}) or {}
            for path in http.get("paths", []):
                backend = path.get("backend", {}) or {}
                svc = backend.get("service", {}) or {}
                svc_name = svc.get("name", "")
                port_num = (svc.get("port", {}) or {}).get("number")
                if host not in host_backends:
                    host_backends[host] = []
                host_backends[host].append({"ns": ns, "svc": svc_name, "port": port_num, "ingress": ing["metadata"]["name"]})

print(f"  Found host rules for: {list(host_backends.keys())}")

for host in HOSTS_404:
    print(f"\n[{host}]")
    backends = host_backends.get(host, [])
    if not backends:
        print("  NO INGRESS RULE FOUND")
        continue

    for b in backends:
        svc_name = b["svc"]
        ns = b["ns"]
        port = b["port"]
        print(f"  ingress={b['ingress']} ns={ns} svc={svc_name}:{port}")

        # Check service
        svc = kube_json(["get", "service", svc_name], ns=ns)
        if not svc:
            print(f"    SERVICE MISSING")
            continue
        ports = svc.get("spec", {}).get("ports", []) or []
        tps = [p.get("targetPort") for p in ports]
        print(f"    Service exists, targetPorts={tps}")

        # Check endpoints
        ep = kube_json(["get", "endpoints", svc_name], ns=ns)
        subsets = (ep or {}).get("subsets", []) or []
        addrs = []
        for s in subsets:
            addrs += s.get("addresses", [])
        if addrs:
            print(f"    {len(addrs)} endpoint(s) ready")
        else:
            print(f"    NO ENDPOINTS - service has no backing pods")
            # Check deployment
            deploy = kube_json(["get", "deployment", svc_name], ns=ns)
            if deploy:
                spec = deploy.get("spec", {})
                status = deploy.get("status", {})
                img = spec.get("template", {}).get("spec", {}).get("containers", [{}])[0].get("image", "?")
                avail = status.get("availableReplicas", 0)
                desired = spec.get("replicas", 1)
                print(f"    Deploy exists: {avail}/{desired} replicas, image={img}")
            else:
                print(f"    Deployment also missing")
