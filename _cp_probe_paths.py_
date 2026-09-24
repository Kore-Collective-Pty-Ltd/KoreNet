import urllib.request

targets = [
    ("korenet-kore-orch", 80),
    ("korenet-koreorchestrator", 80),
    ("korenet-lick", 80),
    ("korenet-sentinel", 80),
    ("korenet-ledger-core", 80),
    ("korenet-koresettlement", 80),
    ("korenet-korerouter", 80),
]

paths = ["/health", "/healthz", "/", "/ping", "/status", "/api/health"]

for svc, port in targets:
    found = False
    for path in paths:
        url = f"http://{svc}:{port}{path}"
        try:
            r = urllib.request.urlopen(url, timeout=3)
            print(f"OK  {svc}{path} -> {r.status}")
            found = True
            break
        except urllib.error.HTTPError as e:
            print(f"HTTP {e.code}  {svc}{path}")
            if e.code < 500:
                found = True
                break
        except Exception as e:
            print(f"ERR {svc}{path} -> {str(e)[:60]}")
    if not found:
        print(f"UNREACHABLE {svc}")
    print()
