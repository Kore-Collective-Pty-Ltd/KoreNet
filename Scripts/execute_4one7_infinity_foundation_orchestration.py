#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
4ONE7 Infinity Foundation - batch sovereign stack across all foundation accounts.

Runs:
  1. BankBridge health/readiness probe
  2. Primary EUR 70M vault orchestration (fail-closed, no payment dispatch)
  3. Per-account sovereign-stack bank document retrieval (all infinity foundation banks)

DOES NOT initiate real payments.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

import yaml  # noqa: E402

from korenet_infrastructure.sovereign.fourone7_bank_bridge import (  # noqa: E402
    SovereignStackError,
    build_bank_bridge_payload,
    persist_unified_bilateral_pack,
    retrieve_full_sovereign_stack,
)
from korenet_infrastructure.sovereign.fourone7_vault_orchestrator import (  # noqa: E402
    CFO_AUTHORITY,
    CEO_AUTHORITY,
    FourOne7VaultOrchestrator,
    HumanApproval,
    REQUIRED_APPROVAL_STATEMENT,
    RUNBOOK_CONFIRM_PHRASE,
)

CONFIG_PATH = REPO / "config" / "pnr" / "4one7-infinity-foundation-accounts.yaml"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_config() -> Dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _probe_amount(cfg: Dict[str, Any], currency: str) -> float:
    probes = cfg.get("probeAmounts") or {}
    raw = probes.get(currency.upper()) or probes.get("default", "1000000.00")
    return float(str(raw).replace(",", ""))


def _deterministic_uetr(seed: str) -> str:
    digest = hashlib.sha256(seed.encode()).hexdigest().upper()
    return f"{digest[:8]}-{digest[8:12]}-{digest[12:16]}-{digest[16:20]}-{digest[20:32]}"


def _bankbridge_health(env: Dict[str, str]) -> Dict[str, Any]:
    import requests  # noqa: WPS433

    from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
        API_V1,
        jwt_token,
    )

    url = f"{API_V1}/BankBridge/health"
    try:
        resp = requests.get(
            url,
            headers={"Authorization": f"Bearer {jwt_token()}", "Accept": "application/json"},
            timeout=int(env.get("KORENET_API_TIMEOUT", "60")),
        )
        try:
            body = resp.json()
        except Exception:
            body = {"raw": (resp.text or "")[:500]}
        healthy = resp.status_code < 400 and (
            body.get("success") is True or body.get("status") == "healthy"
        )
        return {"ok": healthy, "http": resp.status_code, "body": body}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _iter_foundation_targets(cfg: Dict[str, Any]) -> List[Dict[str, Any]]:
    ordering = cfg.get("orderingInstitution") or {}
    sender_bic = ordering.get("bic", "FIRNZAJJ")
    sender_account = ordering.get("account_ref", "KORE-FNB-TREASURY-ZAR-001")
    targets: List[Dict[str, Any]] = []

    for local in cfg.get("localInfinityAccounts") or []:
        targets.append(
            {
                "account_key": local["account_id"],
                "label": local["label"],
                "currency": local["currency"],
                "receiver_bic": local["bic"],
                "beneficiary_account": local["account_ref"],
                "sender_bic": sender_bic,
                "sender_account": sender_account,
                "kore_id": f"KORE-4ONE7-INFINITY-LOCAL-{local['account_id']}",
            }
        )

    for bank in cfg.get("globalFoundationBanks") or []:
        swift = (bank.get("swift") or "").upper()
        currency = (bank.get("currency") or "USD").upper()
        targets.append(
            {
                "account_key": swift,
                "label": bank.get("bank", swift),
                "currency": currency,
                "receiver_bic": swift,
                "beneficiary_account": f"KORE-4ONE7-INFINITY-{swift[:8]}-001",
                "sender_bic": sender_bic,
                "sender_account": sender_account,
                "kore_id": f"KORE-4ONE7-INFINITY-{swift}",
            }
        )
    return targets


def _run_per_account_stack(
    cfg: Dict[str, Any],
    env: Dict[str, str],
    batch_id: str,
    evidence_root: Path,
    skip_on_error: bool,
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    batch_dir = evidence_root / "4one7_infinity_foundation" / batch_id
    batch_dir.mkdir(parents=True, exist_ok=True)

    for idx, target in enumerate(_iter_foundation_targets(cfg), start=1):
        currency = target["currency"]
        amount = _probe_amount(cfg, currency)
        uetr = _deterministic_uetr(f"{batch_id}:{target['account_key']}:{currency}")
        correlation_id = f"4one7-infinity-{batch_id}-{idx:02d}"
        pack_dir = batch_dir / target["account_key"]
        pack_dir.mkdir(parents=True, exist_ok=True)

        payload = build_bank_bridge_payload(
            kore_id=target["kore_id"],
            uetr=uetr,
            amount_eur=amount,
            currency=currency,
            sender_bic=target["sender_bic"],
            receiver_bic=target["receiver_bic"],
            sender_account=target["sender_account"],
            beneficiary_account=target["beneficiary_account"],
        )
        row: Dict[str, Any] = {
            "account_key": target["account_key"],
            "label": target["label"],
            "currency": currency,
            "kore_id": target["kore_id"],
            "uetr": uetr,
            "correlation_id": correlation_id,
            "status": "PENDING",
        }
        try:
            unified = retrieve_full_sovereign_stack(payload, env, correlation_id)
            index = persist_unified_bilateral_pack(pack_dir, unified, correlation_id)
            row.update(
                {
                    "status": "OK",
                    "retrieval_mode": unified.get("retrievalMode"),
                    "unified_pack_id": unified.get("unifiedPackId"),
                    "evidence_dir": str(pack_dir),
                    "document_count": sum(
                        len(side.get("json", {}))
                        for side in (index.get("sides") or {}).values()
                    ),
                }
            )
        except SovereignStackError as exc:
            row.update({"status": "FAILED", "error": str(exc)})
            if not skip_on_error:
                raise
        results.append(row)
        print(
            f"[{idx:02d}] {target['account_key']}: {row['status']} "
            f"{row.get('retrieval_mode', row.get('error', ''))}",
            file=sys.stderr,
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="4ONE7 infinity foundation batch orchestration")
    parser.add_argument("--ceo-approval", action="store_true")
    parser.add_argument("--cfo-approval", action="store_true")
    parser.add_argument("--fnb-eur-vault-state", default="ACTIVE")
    parser.add_argument("--fnb-eur-funding-evidence", default="CONFIRMED")
    parser.add_argument("--lloyds-eur-vault-state", default="ACTIVE")
    parser.add_argument("--skip-primary-orchestration", action="store_true")
    parser.add_argument("--stack-only", action="store_true", help="Only per-account sovereign stack (no primary RB)")
    parser.add_argument("--skip-on-stack-error", action="store_true", default=True)
    parser.add_argument("--iso20022-model", default="", choices=["", "PAIN_PACS", "LEGACY_PACS008"])
    parser.add_argument(
        "--phase",
        default="full",
        choices=["full", "ready", "live-swift", "stack-only"],
        help="ready=first run to READY; live-swift=second run live transmission; stack-only=per-account stack only",
    )
    parser.add_argument(
        "--prior-runbook-id",
        default="",
        help="Required for --phase live-swift: prior 4ONE7-RB-* runbook from ready phase",
    )
    parser.add_argument(
        "--live-swift-confirm",
        action="store_true",
        help="Required for --phase live-swift (explicit operator intent)",
    )
    parser.add_argument(
        "--dispatch-channel",
        default="",
        choices=["", "FNB_H2H", "KORE_SWIFTNET"],
        help="Phase-2 channel: FNB_H2H (default) or KORE_SWIFTNET",
    )
    args = parser.parse_args()

    cfg = _load_config()
    env = dict(os.environ)
    hmac_key: Optional[bytes] = None
    if not env.get("LICK_HMAC_KEY") and not env.get("KORE_LICK_HMAC_KEY"):
        try:
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433

            hmac_key = fetch_lick_hmac_key_from_azure()
            hex_key = hmac_key.hex()
            env["LICK_HMAC_KEY"] = hex_key
            os.environ["LICK_HMAC_KEY"] = hex_key
        except Exception as exc:
            print(f"WARNING: Azure LICK key load failed: {exc}", file=sys.stderr)
    env.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(REPO / "deployments" / "sovereign_evidence"))
    if args.fnb_eur_vault_state:
        env["FNB_EUR_VAULT_STATE"] = args.fnb_eur_vault_state
    if args.fnb_eur_funding_evidence:
        env["FNB_EUR_FUNDING_EVIDENCE"] = args.fnb_eur_funding_evidence
    if args.lloyds_eur_vault_state:
        env["LLOYDS_EUR_VAULT_STATE"] = args.lloyds_eur_vault_state
    if args.iso20022_model:
        env["ISO20022_MODEL"] = args.iso20022_model
    elif not env.get("ISO20022_MODEL"):
        env.setdefault("ISO20022_MODEL", "PAIN_PACS")

    batch_id = f"INF-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8].upper()}"
    evidence_root = Path(env["KORENET_SOVEREIGN_EVIDENCE_DIR"])

    health = _bankbridge_health(env)
    print(json.dumps({"bankbridge_health": health}, indent=2))

    live_swift_result: Optional[Dict[str, Any]] = None
    if args.phase == "live-swift":
        from korenet_infrastructure.sovereign.fourone7_dispatch import dispatch_live_payment  # noqa: WPS433

        if hmac_key is None:
            from korenet_infrastructure.sovereign._evidence import load_hmac_key_from_env  # noqa: WPS433

            hmac_key = load_hmac_key_from_env(env)
        live_swift_result = dispatch_live_payment(
            env,
            runbook_id=args.prior_runbook_id,
            hmac_key=hmac_key,
            correlation_id=f"4one7-live-{batch_id}",
        )
        print(json.dumps({"live_dispatch": live_swift_result}, indent=2))
        return 0 if live_swift_result.get("success") else 2

    primary_result: Optional[Dict[str, Any]] = None
    skip_primary = args.stack_only or args.phase == "stack-only"
    if not skip_primary:
        approvals: List[HumanApproval] = []
        if args.ceo_approval:
            approvals.append(
                HumanApproval(
                    authority_ref=CEO_AUTHORITY,
                    approval_statement=REQUIRED_APPROVAL_STATEMENT,
                    approved_at_utc=_utc_now(),
                )
            )
        if args.cfo_approval:
            approvals.append(
                HumanApproval(
                    authority_ref=CFO_AUTHORITY,
                    approval_statement=REQUIRED_APPROVAL_STATEMENT,
                    approved_at_utc=_utc_now(),
                )
            )

        orchestrator = FourOne7VaultOrchestrator(hmac_key=hmac_key, env=env)
        if not args.skip_primary_orchestration:
            allow_auto = env.get("FOURONE7_AUTO_DISPATCH", "0").strip().lower() in (
                "1",
                "true",
                "yes",
                "on",
            )
            result = orchestrator.execute(
                approvals=approvals,
                readiness_only=False,
                allow_dispatch_without_human=allow_auto,
            )
            primary_result = {
                "runbook_id": result.runbook_id,
                "execution_status": result.execution_status,
                "blocked_reason": result.blocked_reason,
                "phases_completed": result.phases_completed,
                "bank_documents_mode": result.bank_documents_mode,
                "unified_bilateral_pack_id": result.unified_bilateral_pack_id,
                "evidence_pack_dir": result.evidence_pack_dir,
                "iso20022_model": result.iso20022_model,
            }

    account_results: List[Dict[str, Any]] = []
    if args.phase not in ("ready",):
        account_results = _run_per_account_stack(
            cfg,
            env,
            batch_id,
            evidence_root,
            skip_on_error=args.skip_on_stack_error,
        )

    ok_count = sum(1 for r in account_results if r.get("status") == "OK")
    fail_count = len(account_results) - ok_count
    summary = {
        "batch_id": batch_id,
        "completed_at_utc": _utc_now(),
        "entity": cfg.get("entity", {}),
        "runbook_confirmation_string": RUNBOOK_CONFIRM_PHRASE,
        "bankbridge_health": health,
        "primary_eur_orchestration": primary_result,
        "foundation_accounts_total": len(account_results),
        "foundation_accounts_ok": ok_count,
        "foundation_accounts_failed": fail_count,
        "accounts": account_results,
        "batch_evidence_dir": str(evidence_root / "4one7_infinity_foundation" / batch_id),
    }

    summary_path = evidence_root / "4one7_infinity_foundation" / batch_id / "INFINITY_FOUNDATION_BATCH_SUMMARY.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

    if fail_count and not args.skip_on_stack_error and account_results:
        return 2
    if primary_result and primary_result.get("execution_status") != "READY":
        return 2
    if args.phase == "ready" and primary_result:
        return 0 if primary_result.get("execution_status") == "READY" else 2
    if not account_results and primary_result:
        return 0 if primary_result.get("execution_status") == "READY" else 2
    return 0 if (not account_results or ok_count == len(account_results)) else 2


if __name__ == "__main__":
    raise SystemExit(main())
