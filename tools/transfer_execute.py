import os, sys, json, time
from typing import Dict, Any
import requests

API_BASE = (
    os.environ.get("KORE_VAULT_ENDPOINT")
    or os.environ.get("KORENET_API_URL")
    or "https://api.korenet.cloud"
)


def auth_header() -> Dict[str, str]:
    # Prefer KORE_API_KEY if available
    tok = os.environ.get("KORE_API_KEY") or os.environ.get("KORENET_PROD_TOKEN", "")
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def post_json(path: str, payload: Dict[str, Any], timeout: int = 60):
    url = f"{API_BASE}{path}"
    headers = {"Content-Type": "application/json"}
    headers.update(auth_header())
    r = requests.post(url, json=payload, headers=headers, timeout=timeout)
    try:
        data = r.json()
    except Exception:
        data = {"text": r.text}
    return r.status_code, data


def main():
    if len(sys.argv) < 3:
        print("usage: python tools/transfer_execute.py <endpoint_path> <payload.json>")
        print("example endpoint_path: /api/transfer/fnb-from-vault")
        sys.exit(2)
    ep = sys.argv[1]
    p = sys.argv[2]
    with open(p, "r") as f:
        payload = json.load(f)
    code, data = post_json(ep, payload)
    print(json.dumps({"status": code, "response": data}, indent=2))
    if code >= 400:
        sys.exit(1)


if __name__ == "__main__":
    main()
