"""Verify the canary now returns an honest 503 instead of a fake 200."""
import json
import subprocess
import time
import urllib.error
import urllib.request

TARGETS = ["crypto", "gssc", "koreledger", "koremesh",
           "korenet-cardtokenvault", "korenet-globalmesh"]
PATHS = ["/health", "/readyz", "/api/v1/anything", "/admin/delete-everything"]

fails = []
for idx, name in enumerate(TARGETS):
    port = 18200 + idx
    pf = subprocess.Popen(
        ["kubectl", "port-forward", "-n", "default", f"deploy/{name}",
         f"{port}:8080", "--request-timeout=0"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    time.sleep(6)
    print(f"=== {name} ===")
    try:
        for p in PATHS:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}{p}", timeout=8)
                print(f"  {p:<26} -> HTTP 200  *** STILL FAKE-OK ***")
                fails.append(f"{name}{p}")
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")
                ok = e.code == 503
                mark = "OK" if ok else "*** UNEXPECTED ***"
                if not ok:
                    fails.append(f"{name}{p}")
                try:
                    parsed = json.loads(body)
                    shown = f"{parsed.get('status')} / {parsed.get('service')}"
                except Exception:
                    shown = body[:60]
                print(f"  {p:<26} -> HTTP {e.code}  {shown}  {mark}")
            except Exception as ex:
                print(f"  {p:<26} -> ERR {type(ex).__name__}: {ex}")
                fails.append(f"{name}{p}")
    finally:
        pf.terminate()
        pf.wait(timeout=10)

print("\nRESULT:", "ALL HONEST 503" if not fails else f"PROBLEMS: {fails}")
