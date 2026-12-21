import json
import subprocess
import sys
import time

CONTEXT = "akskoreneet"
NAMESPACE = "default"

# (deploy_name, repo, new_tag) — the 46 genuine-drift default-namespace candidates,
# excluding the shared korenet/api-backed ones (bitcoin-node, onekore,
# settlement-module-settlement, verify-module-verify) which need a dedicated check
# of what commit 3de6339d19... actually is before rolling.
CANDIDATES = [
    ("admin", "admin-portal", "live-20260726"),
    ("bank-dashboard", "bank-dashboard", "live-20260726"),
    ("banking", "banking-portal", "ui-f41fb7560dfd"),
    ("dex-dashboard", "dex-dashboard", "apex-20260717-2"),
    ("exchange-dashboard", "exchange-dashboard", "apex-20260717-2"),
    ("fastapi", "fastapi", "20260726-africadash"),
    ("frontend-server", "controlcenter-frontend", "deploy-20260602-retry2"),
    ("gbcc-dashboard", "gbcc-dashboard", "apex-20260717-2"),
    ("investec-pb", "investec-pb", "1.0.0-20260728-f4a2106"),
    ("kcm1-trading-frontend", "kcm1-trading-frontend", "1.0.0-20260815-9850538"),
    ("kore-jpm-liquidity-turbine", "korenet/kore-jpm-liquidity-turbine", "20260723-live"),
    ("koremesh", "korenet/koremesh", "dicheck5-20260805-1558"),
    ("korenet-accounts-orchestrator", "korenet-accounts-orchestrator", "real-20260805-2041"),
    ("korenet-controlcenter-frontend", "controlcenter-frontend", "deploy-20260602-retry2"),
    ("korenet-data", "korenet-data", "real-20260805-2044"),
    ("korenet-superadmin-dashboard", "superadmin-dashboard", "superadmin-live-20260725-2"),
    ("korepaymentmirror", "korepaymentmirror", "20260429-live1"),
    ("koresentinel", "koresentinel", "20260801-real"),
    ("koreswiftnet", "koreswiftnet", "7.7.11-status-request-gate"),
    ("koretradex-platform", "koretradex-platform", "1.0.0-20260815-9850538"),
    ("ledger-core", "ledger-core", "7.7.7-governance-fix-20260426182553"),
    ("messagingrail-adapters", "messagingrail-adapters", "20260429-live1"),
    ("omega20-release-intelligence", "omega20-release-intelligence", "1.0.0-20260720-4cb843e"),
    ("omega20-residency-intelligence", "omega20-residency-intelligence", "1.0.0-20260720-4cb843e"),
    ("omega20-slo-intelligence", "omega20-slo-intelligence", "1.0.0-20260720-4cb843e"),
    ("omega20-vendor-intelligence", "omega20-vendor-intelligence", "1.0.0-20260720-4cb843e"),
    ("omega30-kyc-intelligence", "omega30-kyc-intelligence", "1.0.0-20260720-037b082"),
    ("onboarding-portal", "onboarding-portal", "apex-20260717-2"),
    ("one-dashboard", "one-dashboard", "live-20260726"),
    ("overdraft-dashboard", "overdraft-dashboard", "live-20260726b"),
    ("satellitemesh", "satellitemesh", "20260429-live1"),
    ("sentinel-dashboard", "sentinel-dashboard", "apex-20260717-2"),
    ("sentinelcli", "sentinelcli", "20260609-go3"),
    ("settlement", "settlement", "20260429-live1"),
    ("settlement-observability", "settlement-observability", "77.7.1"),
    ("settlements-dashboard", "settlements-dashboard", "live-20260726"),
    ("swift-dashboard", "swift-dashboard", "live-20260726"),
    ("swift-gateway", "swift-gateway", "7.7.11-status-request-gate"),
    ("togglemanagement", "togglemanagement", "20260429-live1"),
    ("treasury-dashboard", "treasury-dashboard", "live-20260726"),
    ("vault-dashboard", "vault-dashboard", "apex-20260717-2"),
    ("watchtower-dashboard", "watchtower-dashboard", "77.7.6"),
]

ACR = "korenetsacr.azurecr.io"


def kubectl(*args, timeout=60):
    return subprocess.run(
        ["kubectl", "--context", CONTEXT, *args],
        capture_output=True, text=True, timeout=timeout,
    )


def container_name(deploy):
    r = kubectl("get", "deploy", deploy, "-n", NAMESPACE, "-o",
                "jsonpath={.spec.template.spec.containers[0].name}")
    return r.stdout.strip() if r.returncode == 0 else None


def current_image(deploy):
    r = kubectl("get", "deploy", deploy, "-n", NAMESPACE, "-o",
                "jsonpath={.spec.template.spec.containers[0].image}")
    return r.stdout.strip() if r.returncode == 0 else None


results = []
for deploy, repo, tag in CANDIDATES:
    entry = {"deploy": deploy, "repo": repo, "tag": tag}
    cname = container_name(deploy)
    if not cname:
        entry["status"] = "SKIP: deployment not found"
        results.append(entry)
        print(f"[{deploy}] SKIP: deployment not found", flush=True)
        continue

    before_image = current_image(deploy)
    new_image = f"{ACR}/{repo}:{tag}"
    if before_image == new_image:
        entry["status"] = "SKIP: already on target image"
        results.append(entry)
        print(f"[{deploy}] SKIP: already on {new_image}", flush=True)
        continue

    r = kubectl("set", "image", f"deploy/{deploy}", f"{cname}={new_image}", "-n", NAMESPACE)
    if r.returncode != 0:
        entry["status"] = f"FAIL: set image error: {r.stderr[:300]}"
        results.append(entry)
        print(f"[{deploy}] FAIL set-image: {r.stderr[:200]}", flush=True)
        continue

    r = kubectl("rollout", "status", f"deploy/{deploy}", "-n", NAMESPACE, "--timeout=150s", timeout=170)
    rollout_ok = r.returncode == 0

    if rollout_ok:
        cause = f"Roll {deploy} to newest verified ACR tag {tag} (was {before_image})"
        kubectl("annotate", f"deploy/{deploy}", "-n", NAMESPACE,
                f"kubernetes.io/change-cause={cause}", "--overwrite")
        entry["status"] = "OK"
        entry["before"] = before_image
        entry["after"] = new_image
        print(f"[{deploy}] OK: rolled to {new_image}", flush=True)
    else:
        # Roll back immediately on failed/timed-out rollout.
        kubectl("rollout", "undo", f"deploy/{deploy}", "-n", NAMESPACE)
        entry["status"] = f"ROLLED BACK: rollout did not complete cleanly: {r.stdout[-300:]}"
        print(f"[{deploy}] ROLLBACK: rollout failed, undone. {r.stdout[-200:]}", flush=True)

    results.append(entry)
    time.sleep(2)

with open("_rollout_results.json", "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

ok = sum(1 for r in results if r["status"] == "OK")
skip = sum(1 for r in results if r["status"].startswith("SKIP"))
fail = sum(1 for r in results if r["status"].startswith("FAIL") or r["status"].startswith("ROLLED"))
print(f"\nDone. OK={ok} SKIP={skip} FAIL/ROLLED_BACK={fail}", flush=True)
