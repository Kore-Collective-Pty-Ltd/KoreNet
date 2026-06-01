#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sync corridor host account numbers from full sovereign stack + open-banking APIs.

Flow per corridor SWIFT:
  1. GET  /api/v1/sovereign/stack/health
  2. GET  /api/open-banking/nostro/accounts (bulk)
  3. POST /api/open-banking/sync/accounts
  4. GET  /api/v1/open-banking/institution/{swift}/accounts
  5. Merge CoreLedger appsettings + nostro registry stubs
  6. Update config/vaults/sovereign-activated-corridor-vault-pairing.yaml
  7. Write config/corridors/corridor-bank-accounts.json

Usage:
  python Scripts/sync_corridor_accounts_from_sovereign_stack.py [--dry-run] [--apply]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import requests

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence" / "corridor_account_sync"

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "Scripts"))

from korenet_lick_client import (  # noqa: E402
    apply_lick_headers,
    load_dotenv,
    try_load_production_lick_key,
    tls_verify,
)
from korenet_infrastructure.sovereign.corridor_account_sync import (  # noqa: E402
    SovereignCorridorAccountSync,
    corridors_by_swift,
    load_corridor_records,
)
from korenet_infrastructure.sovereign.sovereign_corridor_config import (  # noqa: E402
    load_corridor_records as _load_records,
)

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")


def _correlation_id(explicit: Optional[str]) -> str:
    return explicit or f"SOV-CORRIDOR-ACCT-{uuid.uuid4().hex[:16].upper()}"


def _headers(correlation_id: str) -> Dict[str, str]:
    return {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }


class _ApiClient:
    def __init__(self, headers: Dict[str, str], verify: Any) -> None:
        self._headers = headers
        self._verify = verify

    def get(self, path: str, timeout: int = 120) -> Dict[str, Any]:
        url = f"{API_BASE}{path}"
        signed = apply_lick_headers(dict(self._headers), "{}")
        try:
            resp = requests.get(url, headers=signed, timeout=timeout, verify=self._verify)
            body: Any = resp.json() if resp.text.strip() else {}
            return {
                "path": path,
                "ok": resp.ok,
                "status_code": resp.status_code,
                "body": body,
            }
        except Exception as exc:
            return {"path": path, "ok": False, "error": str(exc)}

    def post(self, path: str, payload: Dict[str, Any], timeout: int = 120) -> Dict[str, Any]:
        url = f"{API_BASE}{path}"
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        signed = apply_lick_headers(dict(self._headers), raw)
        try:
            resp = requests.post(
                url,
                headers=signed,
                data=raw.encode("utf-8"),
                timeout=timeout,
                verify=self._verify,
            )
            body: Any = resp.json() if resp.text.strip() else {}
            return {
                "path": path,
                "ok": resp.ok,
                "status_code": resp.status_code,
                "body": body,
            }
        except Exception as exc:
            return {"path": path, "ok": False, "error": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sync corridor account numbers from sovereign stack APIs"
    )
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--dry-run", action="store_true", help="Resolve only; do not write YAML")
    parser.add_argument("--apply", action="store_true", help="Write pairing YAML + registry JSON")
    parser.add_argument("--skip-sync", action="store_true", help="Skip open-banking POST sync")
    args = parser.parse_args()

    load_dotenv(REPO_ROOT)
    if not try_load_production_lick_key(REPO_ROOT):
        print(json.dumps({"error": "lick_key_unavailable"}), file=sys.stderr)
        return 2

    cid = _correlation_id(args.correlation_id)
    EVIDENCE_ROOT.mkdir(parents=True, exist_ok=True)
    verify = tls_verify()
    client = _ApiClient(_headers(cid), verify)
    syncer = SovereignCorridorAccountSync(repo_root=REPO_ROOT, api_client=client, correlation_id=cid)

    health = syncer.sovereign_stack_health()
    nostro_bulk = syncer.fetch_nostro_bulk()
    nostro_accounts = []
    if nostro_bulk.get("ok"):
        body = nostro_bulk.get("body") or {}
        nostro_accounts = body.get("accounts") or []

    records = _load_records(syncer.pairing_path)
    by_swift = corridors_by_swift(records)
    per_swift_api: Dict[str, Any] = {}

    if not args.skip_sync:
        for swift in sorted(by_swift.keys()):
            per_swift_api[swift] = {
                "openBankingSync": syncer.sync_open_banking(swift),
            }

    resolved = syncer.resolve_all()

    registry_path = syncer.write_registry_json(resolved)
    apply_report: Dict[str, Any] = {"skipped": True}
    if args.apply and not args.dry_run:
        apply_report = syncer.apply_to_pairing_yaml(resolved)

    summary = {
        "correlationId": cid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "apiBase": API_BASE,
        "sovereignHealthOk": health.get("ok"),
        "nostroBulkOk": nostro_bulk.get("ok"),
        "nostroBulkCount": len(nostro_accounts) if isinstance(nostro_accounts, list) else 0,
        "corridorCount": len(resolved),
        "withAccount": sum(1 for r in resolved.values() if r.account_number),
        "stubPending": sum(1 for r in resolved.values() if r.stub),
        "registryPath": str(registry_path.relative_to(REPO_ROOT)),
        "apply": apply_report,
        "corridors": {
            swift: {
                "bank": r.bank,
                "accountNumber": r.account_number,
                "currency": r.currency,
                "source": r.source,
                "stub": r.stub,
            }
            for swift, r in sorted(resolved.items())
        },
    }

    out_file = EVIDENCE_ROOT / f"corridor-account-sync-{cid}.json"
    out_file.write_text(
        json.dumps(
            {
                **summary,
                "health": health,
                "nostroBulk": {"ok": nostro_bulk.get("ok"), "status_code": nostro_bulk.get("status_code")},
                "perSwiftSync": per_swift_api,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2))
    return 0 if summary["sovereignHealthOk"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
