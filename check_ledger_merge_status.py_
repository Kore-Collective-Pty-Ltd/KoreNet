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

import argparse
import glob
import json
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

API_BASE_URL = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud")
KORENET_PROD_TOKEN = os.environ.get("KORENET_PROD_TOKEN", os.environ.get("JWT_BEARER"))
LOGIC_APP_MERGE_URL = os.environ.get("LOGIC_APP_GLOBAL_MERGE_URL")

# Plausible API paths for status and banks (adjust if your API differs)
STATUS_ENDPOINTS = [
    "/api/ledger-sync/status",
    "/api/treasury/merge/status",
    "/api/ledger/merge-status",
]
BANKS_ENDPOINTS = [
    "/api/treasury/banks",
    "/api/banks",
    "/api/ledger-sync/banks",
]

# Global bank ledger sync – auto sync all (override via env for different base path)
GLOBAL_BANK_LEDGER_SYNC_ALL_AUTO_PATH = os.environ.get(
    "GLOBAL_BANK_LEDGER_SYNC_PATH",
    "/global-bank-ledger-sync/sync-all-auto",
)

# Repo path for scanning merge manifests (script directory)
REPO_PATH = os.path.dirname(os.path.abspath(__file__))


def get_headers() -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-KoreNet-Client": "check-ledger-merge-status/1.0",
    }
    if KORENET_PROD_TOKEN:
        headers["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"
    return headers


def _load_merge_status_from_repo_manifests(repo_path: str) -> Optional[Dict[str, Any]]:
    """Load merge status from existing global ledger merge manifests on disk (no stubs)."""
    candidates: List[Tuple[float, str, Dict[str, Any]]] = []

    # 1) Global ledger merge manifests (from execute_global_force_ledger_merge_kore_core_all_ledgers)
    for filepath in glob.glob(
        os.path.join(repo_path, "global_ledger_merge_manifest_*.json")
    ):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            mtime = os.path.getmtime(filepath)
            candidates.append((mtime, filepath, data))
        except (json.JSONDecodeError, OSError) as e:
            logger.debug("Skip manifest %s: %s", filepath, e)

    # 2) Global force manifests (legacy naming)
    for filepath in glob.glob(os.path.join(repo_path, "*global_force*manifest*.json")):
        if filepath in [c[1] for c in candidates]:
            continue
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            mtime = os.path.getmtime(filepath)
            stats = data.get("stats", {})
            if "banks_processed" in stats or "ledgers_merged" in stats:
                candidates.append((mtime, filepath, data))
        except (json.JSONDecodeError, OSError) as e:
            logger.debug("Skip manifest %s: %s", filepath, e)

    if not candidates:
        return None

    # Latest by mtime
    candidates.sort(key=lambda x: x[0], reverse=True)
    _, latest_path, data = candidates[0]

    stats = data.get("stats", {})
    status = data.get("status", "UNKNOWN")
    run_id = data.get("run_id", "")
    completed_at = data.get("completed_at", "")

    return {
        "status": status,
        "run_id": run_id,
        "completed_at": completed_at,
        "source": "repo_manifest",
        "manifest_file": os.path.basename(latest_path),
        "banks_processed": stats.get("banks_processed"),
        "ledgers_merged": stats.get("ledgers_merged"),
        "global_ledger_entries": stats.get("global_ledger_entries"),
        "phases_completed": stats.get("phases_completed"),
        "phase_results": {
            k: {"status": v.get("status") if isinstance(v, dict) else None}
            for k, v in (data.get("phase_results") or {}).items()
        },
    }


def fetch_merge_status(repo_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Get merge status: try API first, then load from repo global ledger merge manifests (no stubs)."""
    repo_path = repo_path or REPO_PATH

    # 1) API
    for path in STATUS_ENDPOINTS:
        url = f"{API_BASE_URL.rstrip('/')}{path}"
        try:
            r = requests.get(url, headers=get_headers(), timeout=15)
            if r.status_code == 200:
                out = r.json()
                if isinstance(out, dict):
                    out["source"] = "api"
                return out
        except requests.exceptions.RequestException as e:
            logger.debug("GET %s: %s", path, e)

    # 2) Repo manifests (real files written by global force ledger merge)
    return _load_merge_status_from_repo_manifests(repo_path)


def fetch_bank_count(repo_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Get bank list/count: try API first, then BANK_REGISTRY from global force ledger merge (no stubs)."""
    repo_path = repo_path or REPO_PATH

    # 1) API
    for path in BANKS_ENDPOINTS:
        url = f"{API_BASE_URL.rstrip('/')}{path}"
        try:
            r = requests.get(url, headers=get_headers(), timeout=15)
            if r.status_code == 200:
                out = r.json()
                if isinstance(out, dict):
                    out["source"] = "api"
                return out
        except requests.exceptions.RequestException as e:
            logger.debug("GET %s: %s", path, e)

    # 2) Authoritative BANK_REGISTRY from global force ledger merge script
    try:
        from execute_global_force_ledger_merge_kore_core_all_ledgers import (
            BANK_REGISTRY,
        )

        banks_list = list(BANK_REGISTRY.keys())
        return {
            "count": len(banks_list),
            "banks": banks_list,
            "source": "BANK_REGISTRY",
            "details": {
                name: {
                    "swift": info.get("swift"),
                    "country": info.get("country"),
                    "regulator": info.get("regulator"),
                }
                for name, info in BANK_REGISTRY.items()
            },
        }
    except ImportError:
        pass

    # 3) From latest merge manifest if available
    manifest_status = _load_merge_status_from_repo_manifests(repo_path)
    if manifest_status and manifest_status.get("banks_processed") is not None:
        return {
            "count": int(manifest_status["banks_processed"]),
            "source": "repo_manifest",
            "run_id": manifest_status.get("run_id"),
        }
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
            return (
                r.json()
                if r.content
                else {"status": "ACCEPTED", "status_code": r.status_code}
            )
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
        "ops_contact": "acbops@korenet.cloud",
        "escalation_contact": "escalate@korenet.cloud",
        "testAmount": 0,
        "signature": "GLOBAL_MERGE_SIGNATURE",
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    try:
        r = requests.post(
            url, json=payload, headers={"Content-Type": "application/json"}, timeout=60
        )
        if r.status_code in (200, 202):
            return (
                r.json()
                if r.content
                else {"status": "ACCEPTED", "status_code": r.status_code}
            )
        return {"error": r.status_code, "body": r.text[:500]}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}


def run_ledger_sync_and_report(repo_path: Optional[str] = None) -> Dict[str, Any]:
    """Run full global force ledger merge (GlobalForceLedgerMergeOrchestrator.execute) and return real manifest (no stubs)."""
    repo_path = repo_path or REPO_PATH
    try:
        from execute_global_force_ledger_merge_kore_core_all_ledgers import (
            GlobalForceLedgerMergeOrchestrator,
        )
    except ImportError as e:
        return {
            "error": f"execute_global_force_ledger_merge_kore_core_all_ledgers not found: {e}"
        }

    orchestrator = GlobalForceLedgerMergeOrchestrator(repo_path)
    manifest = orchestrator.execute()

    stats = manifest.get("stats", {})
    status = manifest.get("status", "")
    ledgers_merged = status == "LEDGER_MERGE_COMPLETED"

    return {
        "ledgers_merged": ledgers_merged,
        "sync_id": manifest.get("run_id", ""),
        "status": status,
        "banks_processed": stats.get("banks_processed"),
        "ledgers_merged_count": stats.get("ledgers_merged"),
        "global_ledger_entries": stats.get("global_ledger_entries"),
        "phases_completed": stats.get("phases_completed"),
        "total_ledgers_synced": stats.get("ledgers_merged"),
        "total_entries_synced": stats.get("global_ledger_entries"),
        "phase_results": {
            k: {"status": v.get("status") if isinstance(v, dict) else None}
            for k, v in (manifest.get("phase_results") or {}).items()
        },
        "errors": [] if ledgers_merged else [status or "MERGE_INCOMPLETE"],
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
    parser = argparse.ArgumentParser(
        description="Check ledger merge status and bank count"
    )
    parser.add_argument(
        "--logic-app-url",
        default=LOGIC_APP_MERGE_URL or None,
        help="Logic App global merge trigger URL (or set LOGIC_APP_GLOBAL_MERGE_URL)",
    )
    parser.add_argument(
        "--run-sync",
        action="store_true",
        help="Run full global ledger merge (GlobalForceLedgerMergeOrchestrator) and report real manifest",
    )
    parser.add_argument(
        "--sync-all-auto",
        action="store_true",
        help="Trigger global-bank-ledger-sync/sync-all-auto endpoint",
    )
    parser.add_argument(
        "-q", "--quiet", action="store_true", help="Only print summary JSON"
    )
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

    # 1) Merge status (API then repo manifests)
    status_data = fetch_merge_status(REPO_PATH)
    if status_data is not None:
        out["merge_status"] = status_data
        if not args.quiet:
            logger.info(
                "Merge status (%s): %s",
                status_data.get("source", "api"),
                json.dumps(status_data, indent=2)[:500],
            )

    # 2) Bank count (API then BANK_REGISTRY then repo manifest)
    banks_data = fetch_bank_count(REPO_PATH)
    if banks_data is not None:
        out["banks_response"] = banks_data
        count = infer_bank_count(banks_data)
        if count is not None:
            out["bank_count"] = count
            if not args.quiet:
                logger.info(
                    "Bank count (%s): %s", banks_data.get("source", "api"), count
                )
        elif not args.quiet:
            logger.info("Banks response: %s", json.dumps(banks_data, indent=2)[:500])

    # 3) Optional: trigger Logic App and show response
    if args.logic_app_url:
        if not args.quiet:
            logger.info("Triggering Logic App global merge...")
        out["logic_app_response"] = trigger_logic_app_merge(args.logic_app_url)
        if not args.quiet:
            logger.info(
                "Logic App response: %s",
                json.dumps(out["logic_app_response"], indent=2),
            )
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
            logger.info(
                "sync-all-auto response: %s",
                json.dumps(out["sync_all_auto_response"], indent=2),
            )

    # 5) Optional: run full ledger sync
    if args.run_sync:
        if not args.quiet:
            logger.info(
                "Running global ledger merge (GlobalForceLedgerMergeOrchestrator)..."
            )
        out["ledger_sync_result"] = run_ledger_sync_and_report(REPO_PATH)
        if not args.quiet and "error" not in out["ledger_sync_result"]:
            r = out["ledger_sync_result"]
            logger.info(
                "Global ledger merge: ledgers_merged=%s, banks_processed=%s, ledgers=%s, entries=%s, phases=%s",
                r.get("ledgers_merged"),
                r.get("banks_processed"),
                r.get("ledgers_merged_count"),
                r.get("global_ledger_entries"),
                r.get("phases_completed"),
            )

    # Summary
    if not args.quiet:
        print()
        print("--- Summary ---")
        print(
            "Merge status:",
            (
                "available"
                if out["merge_status"]
                else "not available (no API or Logic App)"
            ),
        )
        print(
            "Bank count:  ",
            (
                out["bank_count"]
                if out["bank_count"] is not None
                else "not available (no API/BANK_REGISTRY/manifest)"
            ),
        )
        if (
            out.get("ledger_sync_result")
            and "ledgers_merged" in out["ledger_sync_result"]
        ):
            print(
                "Ledgers merged (sync run):",
                out["ledger_sync_result"]["ledgers_merged"],
            )
        if out.get("sync_all_auto_response"):
            print(
                "sync-all-auto:",
                (
                    "ok"
                    if "error" not in out["sync_all_auto_response"]
                    else out["sync_all_auto_response"]
                ),
            )
    else:
        print(json.dumps(out, indent=2, default=str))

    return 0


if __name__ == "__main__":
    sys.exit(main())
