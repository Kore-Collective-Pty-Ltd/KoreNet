import asyncio, json, logging, os, sys, urllib.request, urllib.error
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("sovereign")

def get(url, timeout=8):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        return r.status, r.read().decode()[:500]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
    except Exception as ex:
        return 0, str(ex)[:150]

def post(url, payload, timeout=10):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"}, method="POST")
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return r.status, r.read().decode()[:500]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
    except Exception as ex:
        return 0, str(ex)[:150]

async def run_all():
    print("=" * 60)
    print("SOVEREIGN STACK IN-CLUSTER PARALLEL RUN")
    print(datetime.now(timezone.utc).isoformat())
    print("=" * 60)

    services = {
        "M1 Deployment Service": "http://m1tokendeployment.default.svc.cluster.local:80",
        "GBCC": "http://gbcc.default.svc.cluster.local:8080",
        "GBCC Transaction Flow": "http://gbcc-transaction-flow.default.svc.cluster.local:8080",
        "KoreSettlement": "http://koresettlement.default.svc.cluster.local:80",
        "KorePay": "http://korepay.default.svc.cluster.local:80",
        "Sovereign Core": "http://korenet-sovereign-core.default.svc.cluster.local:8080",
        "Genesis Block07": "http://genesisblock07.default.svc.cluster.local:8080",
        "Genesis Reconcile": "http://genesis-reconcile.default.svc.cluster.local:8080",
        "LICK Sovereign": "http://licksovereign.default.svc.cluster.local:8080",
        "Sovereign Bridge": "http://sovereignbridge.default.svc.cluster.local:8080",
        "KoreOps": "http://korenet-akskoreneet-koreops.korenet.svc.cluster.local:80",
        "ULL": "http://ull.default.svc.cluster.local:8080",
        "Sentinel": "http://sentinel.default.svc.cluster.local:8080",
        "Sentinel API": "http://sentinel-api.default.svc.cluster.local:8080",
        "KoreOrchestrator": "http://korenet-koreorchestrator.default.svc.cluster.local:8080",
        "MCP KoreNet": "http://mcp-korenet.korenet-copilot.svc.cluster.local:8080",
        "MCP EventBus": "http://mcp-eventbus.korenet-copilot.svc.cluster.local:8080",
        "MCP Graph": "http://mcp-graph.korenet-copilot.svc.cluster.local:8080",
        "MCP KoreOracle": "http://mcp-koreoracle.korenet-copilot.svc.cluster.local:8080",
        "Quantum Launcher": "http://quantum-sovereign-launcher.default.svc.cluster.local:8080",
        "KoreNet API": "http://korenet-api.default.svc.cluster.local:8080",
        "CRM Portal": "http://crm-portal.default.svc.cluster.local:8080",
        "NCD Portal": "http://ncd-portal-headless.default.svc.cluster.local:8080",
        "FastAPI": "http://fastapi.default.svc.cluster.local:8080",
    }

    results = {}
    for name, base in services.items():
        for path in ["/health", "/healthz", "/"]:
            sc, body = get(base + path)
            if sc in (200, 301, 302):
                results[name] = f"OK {sc}"
                break
        else:
            results[name] = f"FAIL {sc}: {body[:60]}"

    print("\n=== HEALTH CHECK RESULTS ===")
    ok = fail = 0
    for name, status in sorted(results.items()):
        icon = "OK" if status.startswith("OK") else "!!"
        print(f"  [{icon}] {name:35s} {status}")
        if status.startswith("OK"):
            ok += 1
        else:
            fail += 1

    print(f"\n  Total: {ok + fail}  OK: {ok}  FAIL: {fail}")
    print(f"  Readiness: {ok/(ok+fail)*100:.1f}%")
    print("=" * 60)

asyncio.run(run_all())
