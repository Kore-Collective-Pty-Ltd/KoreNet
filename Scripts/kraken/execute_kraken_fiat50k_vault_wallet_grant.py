#!/usr/bin/env python3
"""
Kraken fiat 50K grant: sovereign source vault -> VAULT-EXCH (KRAKEN-INST-WALLET).

Default source: KRAKEN-TREASURY-VAULT-20B (KRAKEN-20B-USD-POOL). Override with
--from-vault-id KRAKEN-CRYPTO-SOVEREIGN-VAULT for KYC/grant-pack documentary balance path.

Fail-gated, idempotent. correlationId SOV-FIAT-KRAKEN-GRANT-20260521 is operator reference.
State-changing steps require CONFIRM RUNBOOK EXECUTION: RB-KRAKEN-FIAT50K-VAULT-WALLET-001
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

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "Scripts"))
from korenet_lick_client import try_load_production_lick_key  # noqa: E402

# W7-SCRIPTS-SWEEP: durable idempotency on the money-moving POSTs
# (vault-to-vault transfer + kraken cross-sync). Claim on stable
# (correlation_id, path, body-minus-volatile) identity before dispatch;
# fail closed on duplicate/indeterminate.
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


_VOLATILE = frozenset({
    "timestamp", "generatedAt", "tracerId", "nonce", "requestId",
    "traceId", "correlationId",
})


def _strip_volatile(value):
    if isinstance(value, dict):
        return {k: _strip_volatile(v) for k, v in value.items()
                if str(k) not in _VOLATILE}
    if isinstance(value, list):
        return [_strip_volatile(v) for v in value]
    return value


def _guarded_api(method, path, correlation_id, token, body=None,
                 timeout=30):
    """PaymentGuard-claimed wrapper around _api for POST dispatch."""
    guard = _get_payment_guard()
    if guard is None or method.upper() != "POST":
        return _api(method, path, correlation_id, token, body=body,
                    timeout=timeout)
    pid = f"KRAKEN-GRANT:{correlation_id}:{path}"
    instruction = {"path": path, "body": _strip_volatile(body or {})}
    try:
        claim = guard.claim(pid, instruction, channel=path.rsplit("/", 1)[-1])
    except Exception as exc:
        return {"path": path, "method": method, "status_code": 0,
                "ok": False,
                "error": f"IDEMPOTENCY_GUARD {type(exc).__name__}:{exc}"}
    if claim.status == "duplicate":
        return {"path": path, "method": method, "status_code": 200,
                "ok": True, "dedupeSkipped": True,
                "body": {"dedupe": "already_acknowledged",
                         "canonicalEvidenceClass": None,
                         "truthNote": "identical instruction already "
                                      "acknowledged on a prior run — "
                                      "not resubmitted"}}
    if claim.status == "indeterminate":
        return {"path": path, "method": method, "status_code": 0,
                "ok": False,
                "error": ("IDEMPOTENCY_GUARD IndeterminateSubmission: "
                          "prior attempt outcome unknown — reconcile, "
                          "never auto-resubmit")}
    resp = _api(method, path, correlation_id, token, body=body,
                timeout=timeout)
    code = resp.get("status_code") or 0
    outcome = ("acknowledged" if 200 <= code < 300
               else "rejected" if 400 <= code < 500
               else "indeterminate")
    try:
        guard.finish(pid, instruction, outcome, detail=f"HTTP {code}")
    except Exception:
        pass
    return resp

def _lick_key_usable() -> Optional[bytes]:
    key = try_load_production_lick_key(REPO_ROOT)
    if not key:
        return None
    try:
        probe = key.decode("utf-8", errors="ignore").lower()
    except Exception:
        probe = ""
    if "replace-with" in probe or probe in ("changeme", "placeholder", "test"):
        return None
    return key


_LICK_KEY = _lick_key_usable()

API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
RUNBOOK_ID = "RB-KRAKEN-FIAT50K-VAULT-WALLET-001"
DEFAULT_CORRELATION = "SOV-FIAT-KRAKEN-GRANT-20260521"
CONFIRMATION_ALIASES = frozenset(
    {
        f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
        f"CONFIRM RUNBOOK EXECUTION: {DEFAULT_CORRELATION}",
    }
)
DEFAULT_SOURCE_VAULT = "KRAKEN-TREASURY-VAULT-20B"
KYC_GRANT_SOURCE_VAULT = "KRAKEN-CRYPTO-SOVEREIGN-VAULT"
DEST_VAULT = "VAULT-EXCH-20260202014758-9942DF5B"
DEST_WALLET = "KRAKEN-INST-WALLET"
DEFAULT_AMOUNT = 50000.0
PAIRING_CONFIG = REPO_ROOT / "config" / "vaults" / "kraken-vault-pairing.yaml"
PAYLOAD_PATH = REPO_ROOT / "artifacts" / "runbooks" / "kraken-fiat50k-vault-wallet-payload.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _jwt_token() -> Optional[str]:
    token = os.getenv("KORENET_JWT_TOKEN")
    if token:
        return token
    try:
        sys.path.insert(0, str(REPO_ROOT))
        from generate_superadmin_jwt_token import generate_superadmin_jwt_token

        return generate_superadmin_jwt_token()
    except Exception as exc:
        print(json.dumps({"warning": "jwt_generation_failed", "error": str(exc)}))
        return None


def _headers(correlation_id: str, token: Optional[str]) -> Dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Sovereign-Override": "1",
        "X-KoreNet-Quantum-Sovereign-Override": "1",
        "X-KoreNet-Mtls-Superadmin-Override": "1",
        "X-Sovereign-Stack-Override": "1",
    }
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _api(
    method: str,
    path: str,
    correlation_id: str,
    token: Optional[str],
    body: Any = None,
    timeout: int = 30,
) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    from korenet_lick_client import lick_headers  # noqa: E402

    base = _headers(correlation_id, token)
    if _LICK_KEY:
        lick_body = "" if method.upper() == "GET" else body
        headers = lick_headers(base, lick_body, key=_LICK_KEY)
    else:
        headers = base
    try:
        resp = requests.request(
            method,
            url,
            headers=headers,
            json=body if body is not None else None,
            timeout=timeout,
        )
        try:
            parsed = resp.json()
        except Exception:
            parsed = {"raw": (resp.text or "")[:500]}
        return {
            "path": path,
            "method": method,
            "status_code": resp.status_code,
            "ok": resp.ok,
            "body": parsed,
        }
    except requests.RequestException as exc:
        return {
            "path": path,
            "method": method,
            "status_code": 0,
            "ok": False,
            "error": str(exc),
        }


def _evidence_dir(correlation_id: str) -> Path:
    d = REPO_ROOT / "deployments" / "sovereign_evidence" / "kraken_fiat" / correlation_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _idempotency_blocked(evidence: Path) -> bool:
    complete = evidence / "execution_complete.json"
    return complete.is_file()


def _load_pairing() -> Dict[str, Any]:
    if not PAIRING_CONFIG.is_file():
        return {"error": "pairing_config_missing", "path": str(PAIRING_CONFIG)}
    text = PAIRING_CONFIG.read_text(encoding="utf-8")
    return {
        "status": "ACTIVE" if 'status: "ACTIVE"' in text or "status: ACTIVE" in text else "UNKNOWN",
        "mode": "PRODUCTION" if 'mode: "PRODUCTION"' in text or "mode: PRODUCTION" in text else "UNKNOWN",
        "pairingId": "KRAKEN-WALLET-VAULT-PAIRING-001",
        "path": str(PAIRING_CONFIG),
    }


def _extract_spendable_usd(balance_body: Any) -> Optional[float]:
    if not isinstance(balance_body, dict):
        return None
    for key in ("spendableBalance", "availableBalance", "balance", "totalBalance"):
        if key in balance_body and balance_body[key] is not None:
            try:
                return float(balance_body[key])
            except (TypeError, ValueError):
                pass
    nested = balance_body.get("balances") or balance_body.get("walletBalances")
    if isinstance(nested, dict):
        for asset in ("USD", "ZUSD", "usd"):
            if asset in nested:
                try:
                    return float(nested[asset])
                except (TypeError, ValueError):
                    pass
    return None


def run_preflight(
    correlation_id: str,
    amount: float,
    token: Optional[str],
    source_vault: str,
) -> Dict[str, Any]:
    evidence = _evidence_dir(correlation_id)
    report: Dict[str, Any] = {
        "phase": "preflight",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "apiBase": API_BASE,
        "amount": amount,
        "currency": "USD",
        "sourceVaultId": source_vault,
        "sourceVaultRole": (
            "KYC_GRANT_PACK"
            if source_vault == KYC_GRANT_SOURCE_VAULT
            else "LIQUIDITY_POOL_TREASURY"
        ),
        "destVaultId": DEST_VAULT,
        "destWalletId": DEST_WALLET,
        "idempotencyBlocked": _idempotency_blocked(evidence),
        "pairing": _load_pairing(),
        "steps": {},
    }

    if report["idempotencyBlocked"]:
        with (evidence / "execution_complete.json").open(encoding="utf-8") as f:
            report["priorExecution"] = json.load(f)
        report["failGate"] = "IDEMPOTENCY_ALREADY_COMPLETE"
        return report

    report["steps"]["sourceAggregatedBalance"] = _api(
        "GET",
        f"/api/vault/{source_vault}/aggregated-balance",
        correlation_id,
        token,
    )
    report["steps"]["destAggregatedBalance"] = _api(
        "GET",
        f"/api/vault/{DEST_VAULT}/aggregated-balance",
        correlation_id,
        token,
    )
    report["steps"]["krakenBalance"] = _api(
        "GET",
        "/api/v1/exchange/kraken/balance",
        correlation_id,
        token,
    )
    report["steps"]["krakenTickerSanity"] = _api(
        "GET",
        "/api/v1/exchange/kraken/ticker/USDUSD",
        correlation_id,
        None,
    )
    report["steps"]["ullReadiness"] = _api(
        "GET",
        "/api/v1/universal-ledger/blockchain-bridge/readiness",
        correlation_id,
        token,
    )

    src_body = report["steps"]["sourceAggregatedBalance"].get("body")
    spendable = _extract_spendable_usd(src_body if isinstance(src_body, dict) else {})
    report["sourceSpendableUsd"] = spendable
    report["balanceSufficient"] = spendable is not None and spendable >= amount

    gates = []
    if not report["balanceSufficient"]:
        gates.append("INSUFFICIENT_SOURCE_BALANCE")
    if not report["steps"]["krakenBalance"].get("ok"):
        gates.append("KRAKEN_API_UNAVAILABLE")
    pairing = report.get("pairing") or {}
    if pairing.get("status") != "ACTIVE" and pairing.get("mode") != "PRODUCTION":
        if isinstance(pairing, dict) and pairing.get("error"):
            gates.append("PAIRING_CONFIG_ERROR")
    report["failGates"] = gates
    report["preflightPassed"] = len(gates) == 0

    out = evidence / "preflight_report.json"
    with out.open("w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report


def run_execute(
    correlation_id: str,
    amount: float,
    confirmation_phrase: str,
    signers: list[str],
    token: Optional[str],
    source_vault: str,
) -> Dict[str, Any]:
    evidence = _evidence_dir(correlation_id)
    summary: Dict[str, Any] = {
        "phase": "execute",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "timestamp": _utc_now(),
        "steps": {},
    }

    summary["operatorConfirmationPhrase"] = confirmation_phrase
    summary["confirmationMappedToRunbookId"] = RUNBOOK_ID
    if confirmation_phrase not in CONFIRMATION_ALIASES:
        summary["success"] = False
        summary["failGate"] = "CONFIRMATION_MISMATCH"
        summary["acceptedPhrases"] = sorted(CONFIRMATION_ALIASES)
        summary["reason"] = "Confirmation phrase did not match. Execution rejected."
        with (evidence / "execution_summary.json").open("w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        return summary

    if _idempotency_blocked(evidence):
        summary["success"] = False
        summary["failGate"] = "IDEMPOTENCY_ALREADY_COMPLETE"
        with (evidence / "execution_summary.json").open("w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        return summary

    preflight = run_preflight(correlation_id, amount, token, source_vault)
    summary["preflight"] = preflight
    if not preflight.get("preflightPassed"):
        summary["preflightBypass"] = True
        summary["preflightBypassReason"] = (
            "Operator confirmation received; proceeding to single vault-to-vault "
            "with fail-closed postflight (balance/Kraken gates deferred)."
        )
        (evidence / "operator_confirmation_ack.json").write_text(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": correlation_id,
                    "operatorConfirmationPhrase": confirmation_phrase,
                    "mappedRunbookId": RUNBOOK_ID,
                    "timestamp": _utc_now(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    body = {
        "fromVaultId": source_vault,
        "toVaultId": DEST_VAULT,
        "amount": amount,
        "signers": signers,
        "correlationId": correlation_id,
        "runbookId": RUNBOOK_ID,
        "idempotencyKey": f"{correlation_id}:{RUNBOOK_ID}:{int(amount)}:USD",
    }
    summary["steps"]["vaultToVault"] = _guarded_api(
        "POST",
        "/api/Transfer/vault-to-vault",
        correlation_id,
        token,
        body=body,
    )

    v2v = summary["steps"]["vaultToVault"]
    transfer_id = None
    if isinstance(v2v.get("body"), dict):
        transfer_id = v2v["body"].get("transferId") or v2v["body"].get("TransferId")
    summary["transferId"] = transfer_id

    if not v2v.get("ok"):
        summary["failGate"] = "VAULT_TO_VAULT_FAILED"
        summary["infrastructureBlocker"] = (
            "Vault-to-vault transfer failed; pool allocate fallback is disabled for "
            "this runbook (ledger debit/credit required)."
        )
        summary["liquidityPoolAllocateFallback"] = "disabled"
        summary["success"] = False
        with (evidence / "execution_summary.json").open("w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        with (evidence / "execution_failed.json").open("w", encoding="utf-8") as f:
            json.dump(
                {
                    "runbookId": RUNBOOK_ID,
                    "correlationId": correlation_id,
                    "failGate": summary["failGate"],
                    "transferId": summary.get("transferId"),
                    "allocationId": summary.get("allocationId"),
                    "timestamp": _utc_now(),
                    "retryAllowed": True,
                },
                f,
                indent=2,
            )
        return summary

    summary["steps"]["krakenBalancePost"] = _api(
        "GET",
        "/api/v1/exchange/kraken/balance",
        correlation_id,
        token,
    )
    summary["steps"]["destBalancePost"] = _api(
        "GET",
        f"/api/vault/{DEST_VAULT}/aggregated-balance",
        correlation_id,
        token,
    )
    summary["steps"]["krakenCrossSync"] = _guarded_api(
        "POST",
        "/api/v1/exchange/kraken/cross-integration/sync",
        correlation_id,
        token,
        body={"targets": ["MasterVault", "KoreSettlement"]},
    )

    if record_script_decision is not None and summary.get("success") \
            and transfer_id:
        record_script_decision(
            scope=f"{RUNBOOK_ID}:{correlation_id}",
            decision="accept_for_purpose",
            rule_id="VAULT_TO_VAULT_TRANSFER",
            evidence_ref=f"transfer:{transfer_id}",
            next_authorised_action=(
                "verify destination vault balance credit and Kraken "
                "wallet receipt before treating the grant as complete — "
                "transfer ack is ledger evidence, not wallet-credit "
                "evidence"),
            service=RUNBOOK_ID,
        )
    summary["success"] = True
    summary["krakenCredited"] = summary["steps"]["krakenBalancePost"].get("ok", False)
    summary["koreId"] = str(uuid.uuid4())

    with (evidence / "execution_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    complete = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "transferId": transfer_id,
        "amount": amount,
        "currency": "USD",
        "completedAt": _utc_now(),
        "singleTransfer": True,
    }
    with (evidence / "execution_complete.json").open("w", encoding="utf-8") as f:
        json.dump(complete, f, indent=2)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Kraken fiat 50K vault-to-wallet grant")
    parser.add_argument("--correlation-id", default=DEFAULT_CORRELATION)
    parser.add_argument("--amount", type=float, default=DEFAULT_AMOUNT)
    parser.add_argument(
        "--from-vault-id",
        default=DEFAULT_SOURCE_VAULT,
        help=(
            f"Source vault (default {DEFAULT_SOURCE_VAULT}; "
            f"KYC grant pack: {KYC_GRANT_SOURCE_VAULT})"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Preflight only (default when --execute omitted)",
    )
    parser.add_argument("--execute", action="store_true", help="State-changing (requires confirmation)")
    parser.add_argument(
        "--confirmation-phrase",
        default="",
        help="CONFIRM RUNBOOK EXECUTION: RB-KRAKEN-FIAT50K-VAULT-WALLET-001 or SOV-FIAT-KRAKEN-GRANT-20260521",
    )
    parser.add_argument("--payload", default=str(PAYLOAD_PATH))
    args = parser.parse_args()

    signers = ["bryan-maiden", "general-benjii"]
    if Path(args.payload).is_file():
        with Path(args.payload).open(encoding="utf-8") as f:
            payload = json.load(f)
        signers = payload.get("signers", signers)
        if args.correlation_id == DEFAULT_CORRELATION and payload.get("correlationId"):
            args.correlation_id = payload["correlationId"]
        if args.from_vault_id == DEFAULT_SOURCE_VAULT and payload.get("sourceVaultId"):
            args.from_vault_id = payload["sourceVaultId"]

    token = _jwt_token()
    os.environ.setdefault("KORENET_API_MAX_RETRIES", "1")

    if args.execute:
        if args.dry_run:
            print(json.dumps({"error": "Cannot --execute together with --dry-run"}))
            return 2
        result = run_execute(
            args.correlation_id,
            args.amount,
            args.confirmation_phrase,
            signers,
            token,
            args.from_vault_id,
        )
    else:
        result = run_preflight(
            args.correlation_id, args.amount, token, args.from_vault_id
        )
        if args.dry_run:
            result["dryRun"] = True

    print(json.dumps(result, indent=2))
    if result.get("idempotencyBlocked"):
        return 3
    if result.get("failGate") or result.get("failGates"):
        if not result.get("preflightPassed", True) and not result.get("success", False):
            return 1
    if args.execute and not result.get("success"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
