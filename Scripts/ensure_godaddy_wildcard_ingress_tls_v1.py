#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ensure GoDaddy wildcard full-chain TLS on all ingresses with no HTTP/TLS errors.

Phases:
  1. Lint tracked ingress manifests (fail-closed on legacy secrets / cert-manager)
  2. Fix manifests -> wildcardcloudcert-fullchain + ssl-redirect annotations
  3. [optional] Sync secrets + patch live cluster ingresses (requires kubectl + az)
  4. Verify HTTPS on canonical hosts (Go Daddy issuer, no 5xx)

Usage:
  python3 Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py

  python3 Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py \\
    --fix-manifests --apply-cluster --verify-hosts

  python3 Scripts/ensure_godaddy_wildcard_ingress_tls_v1.py --fix-manifests --verify-hosts
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.networking.godaddy_ingress_tls import (  # noqa: E402
    ensure_godaddy_wildcard_ingress_tls,
)

EVIDENCE = REPO / "evidence" / "ingress-tls-godaddy"
ARTIFACTS = REPO / "artifacts" / "ingress_tls_godaddy"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description="ensure-godaddy-wildcard-ingress-tls-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--fix-manifests", action="store_true")
    parser.add_argument("--apply-cluster", action="store_true")
    parser.add_argument("--verify-hosts", action="store_true")
    parser.add_argument("--skip-verify", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--output-json",
        default=str(ARTIFACTS / "ensure-latest.json"),
    )
    args = parser.parse_args()

    verify = args.verify_hosts or not args.skip_verify
    report = ensure_godaddy_wildcard_ingress_tls(
        fix_manifests=args.fix_manifests,
        apply_cluster=args.apply_cluster,
        verify=verify,
        dry_run=args.dry_run,
    )
    report["correlationId"] = args.correlation_id
    report["orchestratorId"] = "ensure-godaddy-wildcard-ingress-tls-v1"
    report["finishedAt"] = _utcnow()

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    out = Path(args.output_json)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sealed = EVIDENCE / f"ensure-{args.correlation_id[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)

    print(json.dumps(report, indent=2))
    if report.get("ok"):
        return 0
    if args.fix_manifests and report.get("manifestLint", {}).get("ok"):
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
