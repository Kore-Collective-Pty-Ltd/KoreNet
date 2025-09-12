import os
import argparse
import time
import requests
import json
from typing import Optional, List, Dict, Any

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER")
VERIFY_TLS = str(os.environ.get("KORENET_VERIFY_TLS", "1")).lower() not in ("0","false","no")

def _h() -> Dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

def _post(path: str, payload: Dict[str, Any]):
    r = requests.post(f"{API_BASE}{path}", headers=_h(), json=payload, timeout=120, verify=VERIFY_TLS)
    r.raise_for_status()
    ct = r.headers.get("content-type", "")
    if isinstance(ct, str) and ct.lower().startswith("application/json"):
        return r.json()
    return r.text

def release_funds(vault_id: str, amount: Optional[str] = None):
    payload: Dict[str, Any] = {"vaultId": vault_id}
    if amount:
        payload["amount"] = amount
    try:
        return _post("/api/vault/release-funds", payload)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code == 404:
            import subprocess, shlex
            cmd = f"kubectl exec -n korenet deployment/korenet-api -- dotnet KoreNet.API.dll vault release-funds --vault-id \"{vault_id}\""
            if amount:
                cmd += f" --amount {amount}"
            cmd += " --currency USD"
            out = subprocess.check_output(shlex.split(cmd), stderr=subprocess.STDOUT, timeout=180).decode()
            return {"server_side":"executed","output":out}
        raise

def dissolve_pairings(vault_id: str, preserve: List[str]):
    payload = {"vaultId": vault_id, "preserve": preserve}
    return _post("/api/vault/dissolve-pairings", payload)

def master_sync(vault_id: str):
    payload = {"vaultId": vault_id}
    return _post("/api/vault/master-sync", payload)

def ull_broadcast(vault_id: str, kore_id: str):
    payload = {"vaultId": vault_id, "koreId": kore_id}
    return _post("/api/vault/ull-broadcast", payload)

def reinstate_pairings(vault_id: str):
    payload = {"vaultId": vault_id}
    return _post("/api/vault/reinstate-pairings", payload)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault-id", required=True)
    ap.add_argument("--kore-id", required=True)
    ap.add_argument("--preserve-escrow", action="store_true")
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()
    if not TOKEN:
        raise SystemExit("Missing KORENET_PROD_TOKEN or JWT_BEARER")
    preserved: List[str] = []
    if args.preserve_escrow:
        preserved = ["INVESTEC-20B-USD-ESCROW", "BOC-HK-20B-USD-ESCROW"]
    timeline = []
    r1 = release_funds(args.vault_id)
    timeline.append({"step":"release","result":r1,"ts":time.time()})
    r2 = dissolve_pairings(args.vault_id, preserved)
    timeline.append({"step":"dissolve","result":r2,"ts":time.time()})
    r3 = master_sync(args.vault_id)
    timeline.append({"step":"master_sync","result":r3,"ts":time.time()})
    r4 = ull_broadcast(args.vault_id, args.kore_id)
    timeline.append({"step":"ull_broadcast","result":r4,"ts":time.time()})
    r5 = reinstate_pairings(args.vault_id)
    timeline.append({"step":"reinstate","result":r5,"ts":time.time()})
    with open(args.out_json, "w") as f:
        json.dump({"vaultId": args.vault_id, "koreId": args.kore_id, "preserved": preserved, "timeline": timeline}, f)
    print(args.out_json)

if __name__ == "__main__":
    main()
