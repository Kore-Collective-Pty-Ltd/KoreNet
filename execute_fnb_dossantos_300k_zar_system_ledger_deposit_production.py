# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""
FNB ZAR 300,000 System Ledger Deposit - PRODUCTION FAIL-GATED
=============================================================
Beneficiary: MR ANTOMIO M F DOS SANTOS | Account 2733286779 | Branch 252942 | FIRNZAJJ

NO SIMULATION - PRODUCTION MODE ONLY - FAIL-GATE ENFORCED
No stubs. No fallback. No hardcoded LICK/JWT secrets.

Requires:
  KORENET_EXECUTION_MODE=execute  (or --mode execute)
  JWT_BEARER or JWT_SECRET
  LICK key via kore_lick_key_shim (KORE_LICK_HMAC_KEY / Azure KV)

Phases (auto path):
  1. CoreLedger deposit POST /api/v1/coreledger/deposit
  2. FORCED_COMMON_LEDGER_MERGE POST /api/v1/ledger/force-merge
  3. FORCED_SETTLE POST /api/v1/settlement/force-settle
  4. FORCED_CREDIT POST /api/v1/credit/force-credit
  5. Generate TXT/PNG/PDF packs (auto merged + manual on-file)
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests
from requests.exceptions import RequestException

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

# The dossantos 300k-deposit pack generator is only needed by this script's own
# standalone deposit flow. Other modules (e.g. the payroll BankBridge) import
# only ``api_post`` from here, so guard this import to keep the module importable
# in images that do not bundle the pack generator (fail-closed at call site).
try:
    from generate_fnb_dossantos_300k_zar_ledger_deposit_pack import (  # noqa: E402
        AMOUNT,
        BEN,
        SYS,
        assert_uetr_v4,
        make_ids,
        write_pack,
    )
except ModuleNotFoundError:  # noqa: WPS440 - generator not present in all images
    AMOUNT = None  # type: ignore[assignment]
    BEN = None  # type: ignore[assignment]
    SYS = None  # type: ignore[assignment]
    assert_uetr_v4 = None  # type: ignore[assignment]
    make_ids = None  # type: ignore[assignment]
    write_pack = None  # type: ignore[assignment]


from kore_lick_key_shim import (  # noqa: E402
    fetch_lick_hmac_key_from_azure,
    get_azure_credential,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)
logging.getLogger("azure").setLevel(logging.WARNING)
logging.getLogger("azure.identity").setLevel(logging.WARNING)
logging.getLogger("azure.core.pipeline.policies.http_logging_policy").setLevel(
    logging.WARNING
)

_jwt_secret_cache: Optional[str] = None
_jwt_token_cache: Optional[str] = None
_auth_lock = threading.Lock()

API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
API_V1 = f"{API_BASE}/api/v1"
MAX_RETRIES = int(os.getenv("KORENET_API_MAX_RETRIES", "3"))
TIMEOUT = int(os.getenv("KORENET_API_TIMEOUT", "120"))

JWT_BEARER = os.getenv("JWT_BEARER", "")
JWT_SECRET = os.getenv("JWT_SECRET", os.getenv("KORENET_JWT_SECRET", ""))
_JWT_KV_SECRET_NAMES = (
    "JWT--SecretKey",
    "KORENET-JWT-SECRET",
    "JWT-SECRET-KEY",
    "jwt-secret",
)

BANNED_SIM_ENV = (
    "KORENET_SIMULATION",
    "SIMULATION_MODE",
    "MOCK_PAYMENTS",
    "ENABLE_SIMULATION",
    "DRY_RUN",
)


class FailGateError(RuntimeError):
    pass


def fail_gate(phase: str, ok: bool, message: str) -> None:
    if not ok:
        raise FailGateError(
            f"FAIL-GATE HALT | Phase: {phase} | {message}\n"
            "No fallback. No stubs. No simulation. Execution terminated."
        )


def assert_production_environment() -> None:
    for name in BANNED_SIM_ENV:
        val = os.getenv(name, "").strip().lower()
        if val in ("1", "true", "yes", "on"):
            fail_gate(
                "preflight",
                False,
                f"{name}={os.getenv(name)} is set; production execution refused.",
            )
    if os.getenv("KORENET_PRODUCTION_MODE", "true").lower() in ("0", "false", "no"):
        fail_gate("preflight", False, "KORENET_PRODUCTION_MODE must not be disabled.")


def lick_canonical(body_json: str) -> str:
    try:
        return json.dumps(json.loads(body_json), separators=(",", ":"))
    except json.JSONDecodeError:
        return body_json.strip()


def lick_sign(body_json: str, ts: int, key: bytes) -> str:
    canonical = lick_canonical(body_json)
    msg = f"{canonical}\n{ts}"
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest()


def _resolve_jwt_secret() -> str:
    global _jwt_secret_cache
    if JWT_SECRET:
        return JWT_SECRET
    if _jwt_secret_cache:
        return _jwt_secret_cache
    with _auth_lock:
        if _jwt_secret_cache:
            return _jwt_secret_cache
        try:
            from azure.core.exceptions import ResourceNotFoundError
            from azure.keyvault.secrets import SecretClient

            vault = os.getenv("AZURE_VAULT_NAME", "koreconfigsa")
            client = SecretClient(
                f"https://{vault}.vault.azure.net", get_azure_credential()
            )
            for name in _JWT_KV_SECRET_NAMES:
                try:
                    val = client.get_secret(name).value
                    if val:
                        logger.info("[auth] JWT signing secret from KV: %s", name)
                        _jwt_secret_cache = val
                        return val
                except ResourceNotFoundError:
                    continue
        except Exception as exc:
            logger.warning("[auth] KV JWT secret lookup failed: %s", exc)
        return ""


def jwt_token() -> str:
    global _jwt_token_cache
    if JWT_BEARER:
        return JWT_BEARER
    if _jwt_token_cache:
        return _jwt_token_cache
    with _auth_lock:
        if _jwt_token_cache:
            return _jwt_token_cache
        secret = _resolve_jwt_secret()
        fail_gate(
            "auth",
            bool(secret),
            "JWT_BEARER or JWT secret in KV (JWT--SecretKey) required.",
        )
        os.environ["KORENET_JWT_SECRET"] = secret
        os.environ["JWT_SECRET"] = secret
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        _jwt_token_cache = generate_superadmin_jwt_token(24)
        return _jwt_token_cache


def warmup_sovereign_api_auth() -> bytes:
    """Preload LICK + JWT once before parallel BankBridge workers (avoids KV/IMDS storms)."""
    lick_key = fetch_lick_hmac_key_from_azure()
    jwt_token()
    return lick_key


# W7-SCRIPTS-SWEEP: durable idempotency for api_post — the shared signed-POST
# choke point used by this executor and by Scripts/* runbook dispatchers that
# import it. Each dispatch is claimed on a stable (payment_id,
# instruction_hash) BEFORE the first attempt; the per-call X-Idempotency-Key
# UUIDs are volatile and give no cross-run dedupe. An ambiguous prior attempt
# fails closed as INDETERMINATE and is never auto-resubmitted.
_SCRIPTS_DIR = REPO / "Scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))
try:
    import payment_idempotency as _pidem  # noqa: E402
except ImportError:
    _pidem = None  # type: ignore[assignment]

_API_POST_GUARD = None


def _get_api_post_guard():
    global _API_POST_GUARD
    if _API_POST_GUARD is None and _pidem is not None:
        _API_POST_GUARD = _pidem.PaymentGuard()
    return _API_POST_GUARD


def _api_post_identity(payload: Dict[str, Any], phase: str):
    pid = str(
        payload.get("uetr")
        or payload.get("koreId")
        or payload.get("kore_id")
        or payload.get("transactionId")
        or payload.get("paymentId")
        or ""
    )
    if not pid:
        pid = (
            "payload-"
            + hashlib.sha256(
                json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
            ).hexdigest()[:24]
        )
    return f"API-POST:{phase}:{pid}", payload


def api_post(
    path: str,
    payload: Dict[str, Any],
    phase: str,
    *,
    lick_key: bytes,
    use_lick: bool = True,
    require_ok: bool = True,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[int, Dict[str, Any]]:
    body = json.dumps(payload, separators=(",", ":"))
    ts = int(time.time())
    headers = {
        "Authorization": f"Bearer {jwt_token()}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "X-Production-Mode": "true",
        "X-Idempotency-Key": str(uuid.uuid4()),
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "fnb-dossantos-300k-ledger-deposit",
    }
    if extra_headers:
        headers.update(extra_headers)
    if use_lick:
        headers["x-lick-ts"] = str(ts)
        headers["x-lick-sig"] = lick_sign(body, ts, lick_key)

    if path.startswith("http://") or path.startswith("https://"):
        url = path
    elif path.startswith("/api/"):
        url = f"{API_BASE}{path}"
    else:
        url = f"{API_V1}{path}"

    # W7: durable claim BEFORE the first dispatch attempt.
    payment_id, _stable_payload = _api_post_identity(payload, phase)
    instruction = {"url": url, "phase": phase, "payload": _stable_payload}
    guard = _get_api_post_guard()
    claim = None
    if guard is not None:
        try:
            claim = guard.claim(payment_id, instruction, channel=phase)
        except Exception as exc:  # PaymentConflict etc. — fail closed
            if require_ok:
                fail_gate(
                    phase, False, f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"
                )
            return 0, {"error": f"IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}"}
        if claim.status == "duplicate":
            logger.info(
                "[%s] dedupe skip — identical instruction already "
                "acknowledged; not resubmitted",
                phase,
            )
            return 200, {
                "success": True,
                "dedupeSkipped": True,
                "dedupe": "already_acknowledged",
                "canonicalEvidenceClass": None,
                "truthNote": "identical instruction already acknowledged "
                "on a prior run (local dedupe marker)",
            }
        if claim.status == "indeterminate":
            err = (
                "IDEMPOTENCY_GUARD IndeterminateSubmission: prior attempt "
                "outcome unknown — reconcile, never auto-resubmit"
            )
            if require_ok:
                fail_gate(phase, False, err)
            return 0, {"error": err}

    last_err: Optional[str] = None
    last_status: Optional[int] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = requests.post(url, data=body, headers=headers, timeout=TIMEOUT)
            try:
                data = resp.json()
            except Exception:
                data = {
                    "raw": (resp.text or "")[:2000],
                    "status_code": resp.status_code,
                }
            if resp.status_code < 400:
                logger.info("[%s] OK HTTP %s", phase, resp.status_code)
                if guard is not None and claim is not None:
                    try:
                        guard.finish(
                            payment_id,
                            instruction,
                            "acknowledged",
                            detail=f"HTTP {resp.status_code}",
                        )
                    except Exception:
                        pass
                return resp.status_code, data
            last_err = f"HTTP {resp.status_code}: {data}"
            last_status = resp.status_code
            logger.warning(
                "[%s] attempt %s/%s %s", phase, attempt, MAX_RETRIES, last_err
            )
        except RequestException as exc:
            last_err = str(exc)
            logger.warning(
                "[%s] attempt %s/%s error: %s", phase, attempt, MAX_RETRIES, exc
            )
        if attempt < MAX_RETRIES:
            time.sleep(2.0 * attempt)
    # Retries exhausted — record the honest terminal outcome. A definitive
    # 4xx is "rejected" (safe to retry later); timeouts/5xx are
    # "indeterminate" (never auto-resubmit).
    if guard is not None and claim is not None:
        try:
            guard.finish(
                payment_id,
                instruction,
                (
                    "rejected"
                    if (last_status is not None and 400 <= last_status < 500)
                    else "indeterminate"
                ),
                detail=(last_err or "API call failed")[:300],
            )
        except Exception:
            pass
    if require_ok:
        fail_gate(phase, False, last_err or "API call failed")
    # Return the real terminal HTTP status, not 0: callers classify 4xx as a
    # definitive refusal ("rejected" — safe to retry after remediation) and a
    # collapsed 0 forced every bank-side refusal into the never-auto-resubmit
    # "indeterminate" bucket, requiring manual reconciliation for clean 4xxs.
    return (last_status or 0), {"error": last_err, "status_code": last_status}


def run_production_pipeline(ids: Dict[str, str], lick_key: bytes) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    results: Dict[str, Any] = {
        "correlationId": correlation_id,
        "productionMode": True,
        "failGateEnforced": True,
        "noSimulation": True,
        "phases": {},
    }

    deposit_payload = {
        "bankId": "FNB-SA",
        "bankName": BEN["bank_name"],
        "bankSwift": BEN["swift_bic"],
        "bankCountry": "ZA",
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "depositType": "SYSTEM_LEDGER_DEPOSIT",
        "instrumentType": "SYSTEM_LEDGER_COLLATERAL",
        "depositorName": SYS["entity"],
        "depositorRegistration": SYS["registration"],
        "reference": ids["kore_id"],
    }
    code, dep = api_post(
        "/coreledger/deposit",
        deposit_payload,
        "coreledger_deposit",
        lick_key=lick_key,
    )
    results["phases"]["coreledger_deposit"] = {"http": code, "response": dep}

    merge_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "mergeReference": ids["merge_ref"],
        "beneficiaryAccount": BEN["account_number"],
        "beneficiaryName": BEN["account_name"],
        "branchCode": BEN["branch_code"],
        "bankSwift": BEN["swift_bic"],
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "productionMode": True,
    }
    code, merge = api_post(
        "/ledger/force-merge",
        merge_payload,
        "ledger_force_merge",
        lick_key=lick_key,
        use_lick=False,
    )
    results["phases"]["ledger_force_merge"] = {"http": code, "response": merge}

    settle_payload = {
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "settlementType": "T+0",
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "beneficiaryAccount": BEN["account_number"],
    }
    code, stl = api_post(
        "/settlement/force-settle",
        settle_payload,
        "settlement_force_settle",
        lick_key=lick_key,
        use_lick=False,
    )
    results["phases"]["settlement_force_settle"] = {"http": code, "response": stl}

    credit_payload = {
        "koreId": ids["kore_id"],
        "accountNumber": BEN["account_number"],
        "accountName": BEN["account_name"],
        "amount": float(AMOUNT),
        "currency": "ZAR",
        "creditType": "SYSTEM_LEDGER_DEPOSIT",
        "mergeReference": ids["merge_ref"],
    }
    code, cred = api_post(
        "/credit/force-credit",
        credit_payload,
        "credit_force_credit",
        lick_key=lick_key,
        use_lick=False,
    )
    results["phases"]["credit_force_credit"] = {"http": code, "response": cred}

    results["depositStatus"] = "POSTED_MERGED_READY_FOR_DEPOSIT"
    return results


def enrich_summary(
    pack_dir: Path, ids: Dict[str, str], api_results: Dict[str, Any]
) -> None:
    for p in pack_dir.glob("execution_summary_*.json"):
        data = json.loads(p.read_text(encoding="utf-8"))
        data["productionExecution"] = api_results
        data["failGateEnforced"] = True
        data["noSimulation"] = True
        p.write_text(json.dumps(data, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="FNB 300K ZAR production ledger deposit"
    )
    parser.add_argument(
        "--mode",
        choices=("execute", "dry_run"),
        default=os.getenv("KORENET_EXECUTION_MODE", "execute"),
        help="execute=live API calls; dry_run=documents only (fail-gate blocks in production)",
    )
    args = parser.parse_args()

    assert_production_environment()
    fail_gate(
        "mode",
        args.mode == "execute",
        "Only --mode execute allowed for production run.",
    )

    ts = datetime.now(timezone.utc)
    ids = make_ids(ts)
    try:
        assert_uetr_v4(ids["uetr"])
    except ValueError as exc:
        fail_gate("uetr", False, str(exc))
    out = (
        REPO
        / "docs"
        / "ledger_deposits"
        / f"fnb_dossantos_300k_zar_PRODUCTION_{ts.strftime('%Y%m%d_%H%M%S')}"
    )
    out.mkdir(parents=True, exist_ok=True)

    logger.info("FNB 300K ZAR SYSTEM LEDGER DEPOSIT - PRODUCTION FAIL-GATED")
    logger.info("API: %s", API_BASE)
    logger.info("KoreID: %s", ids["kore_id"])

    lick_key = fetch_lick_hmac_key_from_azure()
    fail_gate("lick", bool(lick_key), "LICK HMAC key unavailable (fail-closed).")

    api_results = run_production_pipeline(ids, lick_key)
    (out / "production_api_results.json").write_text(
        json.dumps(api_results, indent=2), encoding="utf-8"
    )

    auto_dir, _ = write_pack(out, "01_AUTO_DEPOSITED_MERGED", True, ids=ids, ts=ts)
    manual_dir, _ = write_pack(out, "02_ON_FILE_MANUAL_DEPOSIT", False, ids=ids, ts=ts)
    enrich_summary(auto_dir, ids, api_results)
    enrich_summary(
        manual_dir, ids, {**api_results, "manualPackNote": "on_file_for_beneficiary"}
    )

    master = {
        "generatedAt": ts.isoformat(),
        "correlationId": api_results["correlationId"],
        "amountZAR": str(AMOUNT),
        "beneficiary": BEN,
        "koreId": ids["kore_id"],
        "uetr": ids["uetr"],
        "productionMode": True,
        "failGateEnforced": True,
        "noSimulation": True,
        "autoPack": str(auto_dir),
        "manualPack": str(manual_dir),
        "apiResults": str(out / "production_api_results.json"),
    }
    (out / "MASTER_INDEX.json").write_text(
        json.dumps(master, indent=2), encoding="utf-8"
    )

    logger.info("Output: %s", out)
    logger.info("No stubs. No fallback. Fail-gate enforced.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FailGateError as exc:
        logger.error("%s", exc)
        raise SystemExit(1) from exc
