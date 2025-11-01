import os, sys, json, time
from typing import Dict, Any, Optional
import requests

API_BASE = (
    os.environ.get("KORE_VAULT_ENDPOINT")
    or os.environ.get("KORENET_API_URL")
    or "https://api.korenet.cloud"
)


def auth_header() -> Dict[str, str]:
    tok = os.environ.get("KORE_API_KEY") or os.environ.get("KORENET_PROD_TOKEN", "")
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def post_json(
    path: str,
    payload: Dict[str, Any],
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 60,
):
    url = f"{API_BASE}{path}"
    headers = {"Content-Type": "application/json"}
    headers.update(auth_header())
    if extra_headers:
        headers.update(extra_headers)
    r = requests.post(url, json=payload, headers=headers, timeout=timeout)
    try:
        data = r.json()
    except Exception:
        data = {"text": r.text}
    return r.status_code, data


def main():
    if len(sys.argv) < 2:
        print("usage: python tools/forex_execute.py <payload.json>")
        sys.exit(2)
    p = sys.argv[1]
    with open(p, "r") as f:
        payload = json.load(f)
    code, data = post_json("/api/transfer/fiat-conversion", payload)
    print(json.dumps({"status": code, "response": data}, indent=2))
    if code >= 400:
        sys.exit(1)


if __name__ == "__main__":
    main()
