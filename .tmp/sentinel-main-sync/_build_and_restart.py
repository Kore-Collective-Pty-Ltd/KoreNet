import subprocess, os, time

ACR = "korenetsacr.azurecr.io"
BASE = r"C:\Code\KoreNet\KoreNet\services"
kubectl = os.path.join(os.environ["USERPROFILE"], ".kube", "kubectl.exe")
az = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"

SERVICES = [
    'admin-portal', 'aile-dashboard', 'auth-dashboard', 'bank-dashboard',
    'benjii-dashboard', 'command-dashboard', 'compliance-dashboard', 'dex-dashboard',
    'ecostress-lab', 'exchange-dashboard', 'gbcc-dashboard', 'governance-dashboard',
    'irr-dashboard', 'kip-dashboard', 'ledger-dashboard', 'lick-dashboard',
    'one-dashboard', 'overdraft-dashboard', 'sentinel-dashboard', 'settlements-dashboard',
    'superadmin-dashboard', 'swift-dashboard', 'treasury-dashboard', 'vault-dashboard',
]

print("=== Triggering ACR builds ===")
run_ids = {}
for svc in SERVICES:
    ctx = os.path.join(BASE, svc)
    if not os.path.exists(ctx):
        print(f"  SKIP (no dir): {svc}")
        continue
    tag = f"{ACR}/{svc}:7.7.8-fix"
    r = subprocess.run(
        [az, "acr", "build", "--registry", "korenetsacr",
         "--image", f"{svc}:7.7.8-fix",
         "--no-wait", ctx],
        capture_output=True, text=True
    )
    out = (r.stdout + r.stderr).strip().splitlines()
    last = out[-1] if out else "no output"
    if "Run ID" in (r.stdout + r.stderr) or "queued" in last.lower():
        print(f"  QUEUED: {svc}")
    elif r.returncode == 0:
        print(f"  OK: {svc} -> {last[:60]}")
    else:
        print(f"  ERR: {svc} -> {last[:80]}")

print("\n=== Rolling restarts ===")
for svc in SERVICES:
    r = subprocess.run(
        [kubectl, "rollout", "restart", f"deployment/{svc}", "-n", "default"],
        capture_output=True, text=True
    )
    out = (r.stdout + r.stderr).strip().splitlines()
    print(f"  {svc}: {out[-1] if out else 'no output'}")

print("\nDone.")
