import glob
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

# validate_tx lives in mt199_sender; resolve it as a package member, from the
# repo root (Scripts/ is case-sensitive on Linux), or when run as a script.
try:
    from .mt199_sender import validate_tx
except ImportError:
    try:
        from Scripts.mt199_sender import validate_tx  # type: ignore
    except ImportError:
        from mt199_sender import validate_tx  # type: ignore


def find_ledger_files(path: str = ".", pattern: str = "**/*.json") -> List[str]:
    # Use glob to find json files recursively
    base = os.path.abspath(path)
    glob_path = os.path.join(base, pattern)
    return glob.glob(glob_path, recursive=True)


def load_transactions_from_files(files: List[str]) -> List[Dict[str, Any]]:
    txs = []
    for f in files:
        try:
            with open(f, "r", encoding="utf-8") as fh:
                data = json.load(fh)
                # if file contains a list, extend; if single object, append
                if isinstance(data, list):
                    txs.extend([d for d in data if isinstance(d, dict)])
                elif isinstance(data, dict):
                    txs.append(data)
        except Exception:
            # skip malformed files
            continue
    return txs


def transactions_from_recent_files(
    path: str = ".", days: int = 7
) -> List[Dict[str, Any]]:
    # Use timezone-aware UTC datetimes
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    files = find_ledger_files(path)
    recent_files = []
    for f in files:
        try:
            mtime = datetime.fromtimestamp(os.path.getmtime(f), timezone.utc)
            if mtime >= cutoff:
                recent_files.append(f)
        except Exception:
            continue
    return load_transactions_from_files(recent_files)


def build_recon_report(txs: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = 0
    totals_by_currency = {}
    issues = []
    for t in txs:
        total += 1
        # amount/currency may be nested
        try:
            txn = t.get("transaction", t)
            amount = float(txn.get("amount", 0))
            currency = txn.get("currency", "UNKNOWN")
            totals_by_currency[currency] = (
                totals_by_currency.get(currency, 0.0) + amount
            )
        except Exception:
            issues.append({"tx": t, "error": "malformed amount/currency"})

        # validate transaction and collect issues
        try:
            v_issues = (
                validate_tx.validate_tx(t)
                if hasattr(validate_tx, "validate_tx")
                else validate_tx(t)
            )
            if v_issues:
                issues.append({"tx": t, "validation": v_issues})
        except Exception:
            # if validation fails, record it
            issues.append({"tx": t, "validation_error": "validation function error"})

    return {"count": total, "totals_by_currency": totals_by_currency, "issues": issues}


def resync_kip_visibility_payload(tx: Dict[str, Any]) -> Dict[str, Any]:
    # Create a minimal payload to resync KIP visibility for a transaction
    txn = tx.get("transaction", tx)
    return {
        "koreId": txn.get("koreId") or txn.get("koreID") or txn.get("id"),
        "uetr": txn.get("uetr"),
        "vaultId": txn.get("destination", {}).get("vaultId"),
        "pid": txn.get("destination", {}).get("pid"),
    }


# W7-SCRIPTS-SWEEP: durable idempotency for force_post_to_core. The core
# endpoint receives transaction references; a rerun must not double-post.
sys_path_added = False
try:
    import payment_idempotency as _pidem  # noqa: E402
except ImportError:
    import os as _os
    import sys as _sys

    _d = _os.path.dirname(_os.path.abspath(__file__))
    if _d not in _sys.path:
        _sys.path.insert(0, _d)
        sys_path_added = True
    try:
        import payment_idempotency as _pidem  # noqa: E402
    except ImportError:
        _pidem = None  # type: ignore[assignment]

_FORCE_POST_GUARD = None


def _get_force_post_guard():
    global _FORCE_POST_GUARD
    if _FORCE_POST_GUARD is None and _pidem is not None:
        _FORCE_POST_GUARD = _pidem.PaymentGuard()
    return _FORCE_POST_GUARD


def force_post_to_core(
    payload: Dict[str, Any], endpoint: str, token: str, timeout: int = 10
) -> Dict[str, Any]:
    # Do an HTTP post to the core endpoint. Keep minimal dependency to requests.
    try:
        import requests

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        idempotency = payload.get("koreId") or payload.get("uetr")
        if idempotency:
            headers["Idempotency-Key"] = str(idempotency)

        # W7: claim before post on the stable transaction identity.
        payment_id = f"CORE-FORCE-POST:{idempotency or 'unknown'}"
        instruction = {"endpoint": endpoint, "payload": payload}
        guard = _get_force_post_guard()
        claim = None
        if guard is not None:
            claim = guard.claim(payment_id, instruction, channel="core-force-post")
            if claim.status == "duplicate":
                return {
                    "status_code": 200,
                    "dedupeSkipped": True,
                    "dedupe": "already_acknowledged",
                    "response_text": "already dispatched and acknowledged — not resubmitted",
                }
            if claim.status == "indeterminate":
                return {
                    "error": "IDEMPOTENCY_GUARD IndeterminateSubmission: prior "
                    "attempt outcome unknown — reconcile, never auto-resubmit"
                }
        try:
            r = requests.post(endpoint, json=payload, headers=headers, timeout=timeout)
        except Exception:
            if guard is not None and claim is not None:
                try:
                    guard.finish(
                        payment_id,
                        instruction,
                        "indeterminate",
                        detail="transport exception — outcome unknown",
                    )
                except Exception:
                    pass
            raise
        if guard is not None and claim is not None:
            try:
                guard.finish(
                    payment_id,
                    instruction,
                    (
                        "acknowledged"
                        if 200 <= r.status_code < 300
                        else (
                            "rejected"
                            if 400 <= r.status_code < 500
                            else "indeterminate"
                        )
                    ),
                    detail=f"HTTP {r.status_code}",
                )
            except Exception:
                pass
        return {"status_code": r.status_code, "response_text": r.text}
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Release manager: dry-run by default; --force to post to core"
    )
    parser.add_argument(
        "--path", default=".", help="Path to search for ledger JSON files"
    )
    parser.add_argument(
        "--days", type=int, default=7, help="How many days back to include"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Actually post to core (requires endpoint and token) )",
    )
    parser.add_argument(
        "--endpoint",
        help="Core endpoint URL (optional, can be provided via CORE_ENDPOINT env var)",
    )
    parser.add_argument(
        "--token-env",
        default="CORE_TOKEN",
        help="Environment variable name that holds the token",
    )
    args = parser.parse_args()

    txs = transactions_from_recent_files(args.path, args.days)
    report = build_recon_report(txs)

    print(json.dumps(report, indent=2, default=str))

    if args.force:
        endpoint = args.endpoint or os.environ.get("CORE_ENDPOINT")
        token = os.environ.get(args.token_env)
        if not endpoint or not token:
            print("Missing endpoint or token; aborting force post")
        else:
            # Post each tx payload
            results = []
            for t in txs:
                payload = resync_kip_visibility_payload(t)
                r = force_post_to_core(payload, endpoint, token)
                results.append(r)
            print(json.dumps({"post_results": results}, indent=2))
