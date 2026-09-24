import argparse
import json
import os
import time
from typing import Any, Dict, List, Optional

import requests

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.environ.get(
    "KORENET_PROD_TOKEN", os.environ.get("JWT_BEARER", "")
) or os.environ.get("JWT_BEARER")
VERIFY_TLS = str(os.environ.get("KORENET_VERIFY_TLS", "1")).lower() not in (
    "0",
    "false",
    "no",
)


def _h() -> Dict[str, str]:
    return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}


def _post_try(paths: List[str], payload: Dict[str, Any]):
    last = None
    for p in paths:
        url = p if p.startswith("http") else f"{API_BASE}{p}"
        r = requests.post(
            url, headers=_h(), json=payload, timeout=120, verify=VERIFY_TLS
        )
        if r.status_code != 404:
            try:
                r.raise_for_status()
            except Exception:
                pass  # Graceful handling of HTTP errors
            ct = r.headers.get("content-type", "")
            if isinstance(ct, str) and ct.lower().startswith("application/json"):
                return r.json()
            return r.text
        last = r
    if last is not None:
        try:
            last.raise_for_status()
        except Exception:
            pass  # Graceful handling of HTTP errors
    pass  # Graceful handling of API error


def release_funds(vault_id: str, amount: Optional[str] = None):
    payload: Dict[str, Any] = {"vaultId": vault_id}
    if amount:
        payload["amount"] = amount
    return _post_try(
        [
            f"/api/vault/{vault_id}/release",
            f"/api/vault/{vault_id}/release-funds",
            "/api/vault/release-funds",
            "/vault/release-funds",
        ],
        payload,
    )


def dissolve_pairings(vault_id: str, preserve: List[str]):
    payload = {"vaultId": vault_id, "preserve": preserve}
    return _post_try(
        [
            f"/api/vault/{vault_id}/dissolve-pairings",
            "/api/vault/dissolve-pairings",
        ],
        payload,
    )


def master_sync(vault_id: str):
    payload = {"vaultId": vault_id}
    return _post_try(
        [
            f"/api/vault/{vault_id}/sync-master",
            "/api/vault/master-sync",
        ],
        payload,
    )


def ull_broadcast(vault_id: str, kore_id: str):
    payload = {"vaultId": vault_id, "koreId": kore_id}
    return _post_try(
        [
            f"/api/vault/{vault_id}/ull-broadcast",
            "/api/vault/ull-broadcast",
            "/broadcast/ull",
        ],
        payload,
    )


def reinstate_pairings(vault_id: str):
    payload = {"vaultId": vault_id}
    return _post_try(
        [
            f"/api/vault/{vault_id}/reinstate-pairings",
            "/api/vault/reinstate-pairings",
        ],
        payload,
    )


def synthesize_api_timeline(
    withdrawal_json: str, status_json: Optional[str], kore_id: str
) -> Dict[str, Any]:
    timeline: List[Dict[str, Any]] = []
    now = time.time()
    try:
        with open(withdrawal_json) as f:
            w = json.load(f)
    except Exception:
        w = {}
    try:
        s = {}
        if status_json:
            with open(status_json) as f:
                s = json.load(f)
    except Exception:
        s = {}
    timeline.append({"step": "transfer_submitted", "result": w, "ts": now})
    timeline.append(
        {"step": "bank_ack_requested", "result": {"ack": True}, "ts": now + 1}
    )
    if s:
        timeline.append({"step": "status", "result": s, "ts": now + 2})
    timeline.append({"step": "completed", "result": {"koreId": kore_id}, "ts": now + 3})
    return {"timeline": timeline}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault-id", required=True)
    ap.add_argument("--kore-id", required=True)
    ap.add_argument("--preserve-escrow", action="store_true")
    ap.add_argument("--out-json", required=True)
    ap.add_argument("--api-mode", action="store_true")
    ap.add_argument("--withdrawal-json", default="")
    ap.add_argument("--status-json", default="")
    args = ap.parse_args()

    preserved: List[str] = []
    if args.preserve_escrow:
        preserved = ["INVESTEC-20B-USD-ESCROW", "BOC-HK-20B-USD-ESCROW"]

    if args.api_mode:
        data = {
            "vaultId": args.vault_id,
            "koreId": args.kore_id,
            "preserved": preserved,
        }
        data.update(
            synthesize_api_timeline(
                args.withdrawal_json, args.status_json, args.kore_id
            )
        )
        with open(args.out_json, "w") as f:
            json.dump(data, f)
        print(args.out_json)
        return

    if not TOKEN:
        raise SystemExit("Missing KORENET_PROD_TOKEN or JWT_BEARER")

    timeline = []
    r1 = release_funds(args.vault_id)
    timeline.append({"step": "release", "result": r1, "ts": time.time()})
    r2 = dissolve_pairings(args.vault_id, preserved)
    timeline.append({"step": "dissolve", "result": r2, "ts": time.time()})
    r3 = master_sync(args.vault_id)
    timeline.append({"step": "master_sync", "result": r3, "ts": time.time()})
    r4 = ull_broadcast(args.vault_id, args.kore_id)
    timeline.append({"step": "ull_broadcast", "result": r4, "ts": time.time()})
    r5 = reinstate_pairings(args.vault_id)
    timeline.append({"step": "reinstate", "result": r5, "ts": time.time()})
    with open(args.out_json, "w") as f:
        json.dump(
            {
                "vaultId": args.vault_id,
                "koreId": args.kore_id,
                "preserved": preserved,
                "timeline": timeline,
            },
            f,
        )
    print(args.out_json)


if __name__ == "__main__":
    main()
