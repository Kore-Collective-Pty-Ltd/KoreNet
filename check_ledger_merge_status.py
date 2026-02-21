#!/usr/bin/env python3
"""
Check Ledger Merge Status and Bank Count
========================================
Queries merge status and bank count from KoreNet API and optional Logic App.
Use for: "Are the ledgers merged yet?" and "How many banks?"

Usage:
  python check_ledger_merge_status.py
  python check_ledger_merge_status.py --logic-app-url "https://..."  # trigger and show response
  python check_ledger_merge_status.py --sync-all-auto                # trigger global-bank-ledger-sync/sync-all-auto
  python check_ledger_merge_status.py --run-sync                     # run full ledger sync and report
"""

import os
import sys
import json
import argparse
import logging
import requests
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud")
KORENET_PROD_TOKEN = os.environ.get("KORENET_PROD_TOKEN", os.environ.get("JWT_BEARER", ""))
LOGIC_APP_MERGE_URL = os.environ.get("LOGIC_APP_GLOBAL_MERGE_URL", "")

# Plausible API paths for status and banks (adjust if your API differs)
STATUS_ENDPOINTS = [
    "/api/v1/ledger-sync/status",
    "/api/v1/treasury/merge/status",
    "/api/v1/ledger/merge-status",
]
BANKS_ENDPOINTS = [
    "/api/v1/treasury/banks",
    "/api/v1/banks",
    "/api/v1/ledger-sync/banks",
]

# Global bank ledger sync – auto sync all (override via env for different base path)
GLOBAL_BANK_LEDGER_SYNC_ALL_AUTO_PATH = os.environ.get(
    "GLOBAL_BANK_LEDGER_SYNC_PATH",
    "/global-bank-ledger-sync/sync-all-auto",
)


def get_headers() -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "check-ledger-merge-status/1.0",
    }
    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"
    return headers


def fetch_merge_status() -> Optional[Dict[str, Any]]:
    """Try to get merge status from API."""
    for path in STATUS_ENDPOINTS:
        url = f"{API_BASE_URL.rstrip('/')}{path}"
        try:
            r = requests.get(url, headers=get_headers(), timeout=15)
            if r.status_code == 200:
                return r.json()
        except requests.exceptions.RequestException as e:
            logger.debug("GET %s: %s", path, e)
    return None


def fetch_bank_count() -> Optional[Dict[str, Any]]:
    """Try to get bank list or count from API."""
    for path in BANKS_ENDPOINTS:
        url = f"{API_BASE_URL.rstrip('/')}{path}"
        try:
            r = requests.get(url, headers=get_headers(), timeout=15)
            if r.status_code == 200:
                return r.json()
        except requests.exceptions.RequestException as e:
            logger.debug("GET %s: %s", path, e)
    return None


def trigger_global_bank_ledger_sync_all_auto() -> Optional[Dict[str, Any]]:
    """POST to global-bank-ledger-sync/sync-all-auto to run sync-all-auto."""
    url = f"{API_BASE_URL.rstrip('/')}{GLOBAL_BANK_LEDGER_SYNC_ALL_AUTO_PATH}"
    payload = {
        "mode": "sync-all-auto",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    try:
        r = requests.post(url, headers=get_headers(), json=payload, timeout=120)
        if r.status_code in (200, 201, 202):
            return r.json() if r.content else {"status": "ACCEPTED", "status_code": r.status_code}
        return {"error": r.status_code, "body": (r.text[:500] if r.text else "")}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def trigger_logic_app_merge(url: str) -> Optional[Dict[str, Any]]:
    """POST to Logic App global merge trigger and return response."""
    payload = {
        "bank": "ALL",
        "treasuryRef": "GLOBAL_MERGE",
        "operatingRef": "GLOBAL_MERGE",
        "settlementRef": "GLOBAL_MERGE",
        "courtesyDepositRef": "GLOBAL_MERGE",
        "currency": "ZAR",
        "jurisdiction": "ZA",
        "mode": "MERGE_ALL",
        "ledger_classification_confirmed": True,
        "callable": True,
        "internal_journal_enabled": True,
        "ops_contact": "ops@korenet.cloud",
        "escalation_contact": "escalate@korenet.cloud",
        "testAmount": 0,
        "signature": "GLOBAL_MERGE_SIGNATURE",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        r = requests.post(url, json=payload, headers={"Content-Type": "application/json"}, timeout=60)
        if r.status_code in (200, 202):
            return r.json() if r.content else {"status": "ACCEPTED", "status_code": r.status_code}
        return {"error": r.status_code, "body": r.text[:500]}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def run_ledger_sync_and_report() -> Dict[str, Any]:
    """Run comprehensive ledger sync (sync phase only) and return summary."""
    try:
        from execute_comprehensive_ledger_sync_orchestrator import (
            ComprehensiveLedgerSyncOrchestrator,
            get_auth_headers,
        )
    except ImportError:
        return {"error": "execute_comprehensive_ledger_sync_orchestrator not found"}

    orch = ComprehensiveLedgerSyncOrchestrator()
    result = orch.execute_comprehensive_sync(
        sync_vaults=True,
        broadcast_after_sync=True,
    )
    return {
        "ledgers_merged": result.success,
        "sync_id": result.sync_id,
        "total_ledgers_synced": result.total_ledgers_synced,
        "total_entries_synced": result.total_entries_synced,
        "duration_seconds": result.duration_seconds,
        "errors": result.errors,
    }


def infer_bank_count(data: Any) -> Optional[int]:
    """Infer bank count from API response (list length or count field)."""
    if data is None:
        return None
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        if "count" in data:
            return int(data["count"])
        if "banks" in data and isinstance(data["banks"], list):
            return len(data["banks"])
        if "total" in data:
            return int(data["total"])
        if "items" in data and isinstance(data["items"], list):
            return len(data["items"])
    return None


def main():
    parser = argparse.ArgumentParser(description="Check ledger merge status and bank count")
    parser.add_argument(
        "--logic-app-url",
        default=LOGIC_APP_MERGE_URL or None,
        help="Logic App global merge trigger URL (or set LOGIC_APP_GLOBAL_MERGE_URL)",
    )
    parser.add_argument(
        "--run-sync",
        action="store_true",
        help="Run full ledger sync orchestration and report whether ledgers merged",
    )
    parser.add_argument(
        "--sync-all-auto",
        action="store_true",
        help="Trigger global-bank-ledger-sync/sync-all-auto endpoint",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="Only print summary JSON")
    args = parser.parse_args()

    out: Dict[str, Any] = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "merge_status": None,
        "bank_count": None,
        "banks_response": None,
        "logic_app_response": None,
        "ledger_sync_result": None,
        "sync_all_auto_response": None,
    }

    # 1) Merge status from API
    status_data = fetch_merge_status()
    if status_data is not None:
        out["merge_status"] = status_data
        if not args.quiet:
            logger.info("Merge status (API): %s", json.dumps(status_data, indent=2)[:500])

    # 2) Bank count from API
    banks_data = fetch_bank_count()
    if banks_data is not None:
        out["banks_response"] = banks_data
        count = infer_bank_count(banks_data)
        if count is not None:
            out["bank_count"] = count
            if not args.quiet:
                logger.info("Bank count (API): %s", count)
        elif not args.quiet:
            logger.info("Banks response: %s", json.dumps(banks_data, indent=2)[:500])

    # 3) Optional: trigger Logic App and show response
    if args.logic_app_url:
        if not args.quiet:
            logger.info("Triggering Logic App global merge...")
        out["logic_app_response"] = trigger_logic_app_merge(args.logic_app_url)
        if not args.quiet:
            logger.info("Logic App response: %s", json.dumps(out["logic_app_response"], indent=2))
        # Infer merge status from Logic App if we didn't get it from API
        if out["merge_status"] is None and isinstance(out["logic_app_response"], dict):
            out["merge_status"] = {
                "status": out["logic_app_response"].get("status", "UNKNOWN"),
                "source": "logic_app",
            }

    # 4) Optional: trigger global-bank-ledger-sync/sync-all-auto
    if args.sync_all_auto:
        if not args.quiet:
            logger.info("Triggering global-bank-ledger-sync/sync-all-auto...")
        out["sync_all_auto_response"] = trigger_global_bank_ledger_sync_all_auto()
        if not args.quiet:
            logger.info("sync-all-auto response: %s", json.dumps(out["sync_all_auto_response"], indent=2))

    # 5) Optional: run full ledger sync
    if args.run_sync:
        if not args.quiet:
            logger.info("Running comprehensive ledger sync...")
        out["ledger_sync_result"] = run_ledger_sync_and_report()
        if not args.quiet and "error" not in out["ledger_sync_result"]:
            r = out["ledger_sync_result"]
            logger.info(
                "Ledger sync: ledgers_merged=%s, ledgers_synced=%s, entries=%s",
                r.get("ledgers_merged"),
                r.get("total_ledgers_synced"),
                r.get("total_entries_synced"),
            )

    # Summary
    if not args.quiet:
        print()
        print("--- Summary ---")
        print("Merge status:", "available" if out["merge_status"] else "not available (no API or Logic App)")
        print("Bank count:  ", out["bank_count"] if out["bank_count"] is not None else "not available (no API)")
        if out.get("ledger_sync_result") and "ledgers_merged" in out["ledger_sync_result"]:
            print("Ledgers merged (sync run):", out["ledger_sync_result"]["ledgers_merged"])
        if out.get("sync_all_auto_response"):
            print("sync-all-auto:", "ok" if "error" not in out["sync_all_auto_response"] else out["sync_all_auto_response"])
    else:
        print(json.dumps(out, indent=2, default=str))

    return 0


if __name__ == "__main__":
    sys.exit(main())
