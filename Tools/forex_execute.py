import json
import os
import sys
import uuid
from typing import Any, Dict, Optional

import requests

API_BASE = os.environ["KORENET_API_URL"]


def auth_header() -> Dict[str, str]:
    tok = os.environ.get("KORE_API_KEY") or os.environ["KORENET_PROD_TOKEN"]
    return {"Authorization": f"Bearer {tok}"}


def post_json(
    path: str,
    payload: Dict[str, Any],
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 15,
):
    url = f"{API_BASE}{path}"
    idempotency_key = str(uuid.uuid4())
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "X-Idempotency-Key": idempotency_key,
    }
    headers.update(auth_header())
    if extra_headers:
        headers.update(extra_headers)
    r = requests.post(url, json=payload, headers=headers, timeout=timeout)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"POST {path} failed with status {r.status_code}: {r.text[:500]}"
        )
    data = r.json()
    return r.status_code, data


def main():
    if len(sys.argv) < 2:
        print("usage: python Tools/forex_execute.py <payload.json>")
        sys.exit(2)
    p = sys.argv[1]
    with open(p, "r") as f:
        payload = json.load(f)
    code, data = post_json("/api/transfer/fiat-conversion", payload)
    print(json.dumps({"status": code, "response": data}, indent=2))


if __name__ == "__main__":
    main()
