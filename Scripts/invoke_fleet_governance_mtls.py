#!/usr/bin/env python3
"""POST fleet governance endpoints using wildcardcloudcert client mTLS."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from resolve_godaddy_korenetcloud_mtls import resolve  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-base", default="https://api.korenet.cloud")
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--governance-probe", default="sovereign-fleet-readiness")
    parser.add_argument(
        "--action",
        choices=("dry-run", "attest"),
        required=True,
    )
    parser.add_argument("--body-json", default="")
    parser.add_argument("--refresh-cert", action="store_true")
    args = parser.parse_args()

    cert_path, key_path = resolve(refresh=args.refresh_cert)
    headers = {
        "X-Correlation-Id": args.correlation_id,
        "X-Governance-Probe": args.governance_probe,
        "Content-Type": "application/json",
    }
    if args.action == "dry-run":
        url = f"{args.api_base.rstrip('/')}/api/v1/fleet/governance/status-check/dry-run"
        body = None
    else:
        url = f"{args.api_base.rstrip('/')}/api/v1/fleet/governance/training/attest"
        body = json.loads(args.body_json) if args.body_json else {}

    with httpx.Client(
        cert=(str(cert_path), str(key_path)),
        verify=False,
        timeout=30.0,
    ) as client:
        response = client.post(url, headers=headers, json=body)

    print(
        json.dumps(
            {
                "statusCode": response.status_code,
                "cert": str(cert_path),
                "url": url,
                "body": response.text[:2000],
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
