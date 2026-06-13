import urllib.request, urllib.error, json, time
from datetime import datetime, timezone

def check(name, url, timeout=8):
    for path in ["/health", "/healthz", "/"]:
        try:
            r = urllib.request.urlopen(url + path, timeout=timeout)
            return name, "OK", r.status, path
        except urllib.error.HTTPError as e:
            if e.code < 500:
                return name, "OK", e.code, path
        except:
            pass
    return name, "TIMEOUT", 0, ""

print("=" * 60)
print("SOVEREIGN STACK ORDERED EXECUTION")
print(datetime.now(timezone.utc).isoformat())
print("=" * 60)

layers = [
    ("Layer 1: Persistence + API", [
        ("KoreNet API", "http://korenet-api.default.svc.cluster.local:8080"),
        ("FastAPI", "http://fastapi.default.svc.cluster.local:8080"),
        ("CRM Portal", "http://crm-portal.default.svc.cluster.local:8080"),
    ]),
    ("Layer 2: Security + Observability", [
        ("Sentinel", "http://sentinel.default.svc.cluster.local:80"),
        ("Sentinel API", "http://sentinel-api.default.svc.cluster.local:80"),
    ]),
    ("Layer 3: MCP Servers", [
        ("MCP KoreNet", "http://mcp-korenet.korenet-copilot.svc.cluster.local:8080"),
        ("MCP EventBus", "http://mcp-eventbus.korenet-copilot.svc.cluster.local:8080"),
        ("MCP Graph", "http://mcp-graph.korenet-copilot.svc.cluster.local:8080"),
        ("MCP KoreOracle", "http://mcp-koreoracle.korenet-copilot.svc.cluster.local:8080"),
    ]),
    ("Layer 4: Payment + Settlement", [
        ("GBCC", "http://gbcc.default.svc.cluster.local:8080"),
        ("GBCC Transaction Flow", "http://gbcc-transaction-flow.default.svc.cluster.local:8080"),
        ("KorePay", "http://korepay.default.svc.cluster.local:80"),
        ("KoreSettlement", "http://koresettlement.default.svc.cluster.local:80"),
        ("KoreOps", "http://korenet-akskoreneet-koreops.korenet.svc.cluster.local:80"),
    ]),
    ("Layer 5: Blockchain + Ledger", [
        ("Genesis Block07", "http://genesisblock07.default.svc.cluster.local:80"),
        ("Genesis Reconcile", "http://genesis-reconcile.default.svc.cluster.local:80"),
        ("ULL", "http://ull.default.svc.cluster.local:80"),
    ]),
    ("Layer 6: Sovereign + Bridges", [
        ("Sovereign Core", "http://korenet-sovereign-core.default.svc.cluster.local:80"),
        ("LICK Sovereign", "http://licksovereign.default.svc.cluster.local:80"),
        ("Sovereign Bridge", "http://sovereignbridge.default.svc.cluster.local:80"),
    ]),
    ("Layer 7: M1 + Monetary", [
        ("M1 Deployment Service", "http://m1tokendeployment.default.svc.cluster.local:80"),
    ]),
    ("Layer 8: Portals", [
        ("NCD Portal", "http://ncd-portal-headless.default.svc.cluster.local:8080"),
        ("Quantum Launcher", "http://quantum-sovereign-launcher.default.svc.cluster.local:8080"),
    ]),
]

total_ok = total_fail = 0
for layer_name, services in layers:
    print(f"\n--- {layer_name} ---")
    layer_ok = 0
    for name, url in services:
        n, status, code, path = check(name, url)
        icon = "+" if status == "OK" else "X"
        print(f"  [{icon}] {name:30s} {status} {code} {path}")
        if status == "OK":
            layer_ok += 1
            total_ok += 1
        else:
            total_fail += 1
    print(f"  Layer result: {layer_ok}/{len(services)}")

print(f"\n{'=' * 60}")
print(f"TOTAL: {total_ok}/{total_ok + total_fail} services healthy")
print(f"Readiness: {total_ok/(total_ok+total_fail)*100:.1f}%")
print("=" * 60)
