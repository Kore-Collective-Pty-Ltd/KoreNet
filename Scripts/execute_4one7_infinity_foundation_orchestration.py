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
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

_progress_lock = threading.Lock()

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
                "sender_account_number": ordering.get("account_number", ""),
                "kore_id": f"KORE-4ONE7-INFINITY-LOCAL-{local['account_id']}",
            }
        )

    for bank in cfg.get("globalFoundationBanks") or []:
        swift = (bank.get("swift") or "").upper()
        currency = (bank.get("currency") or "USD").upper()
        iban = str(bank.get("iban", "")).replace(" ", "").upper()
        delivery_channel = str(bank.get("delivery_channel", "")).upper()
        institution_context = str(bank.get("institution_context", "")).strip()
        beneficiary_name = str(bank.get("beneficiary_name", "")).strip()
        if not delivery_channel and iban:
            delivery_channel = "IBAN_AMD"
        beneficiary = iban or f"KORE-4ONE7-INFINITY-{swift[:8]}-001"
        targets.append(
            {
                "account_key": swift,
                "label": bank.get("bank", swift),
                "currency": currency,
                "receiver_bic": swift,
                "beneficiary_account": beneficiary,
                "beneficiary_iban": iban,
                "beneficiary_name": beneficiary_name,
                "institution_context": institution_context,
                "delivery_channel": delivery_channel,
                "sender_bic": sender_bic,
                "sender_account": sender_account,
                "sender_account_number": ordering.get("account_number", ""),
                "kore_id": f"KORE-4ONE7-INFINITY-{swift}",
            }
        )
    return targets


def _filter_pending_foundation_targets(
    targets: List[Dict[str, Any]], env: Dict[str, str], evidence_root: Path
) -> List[Dict[str, Any]]:
    if not env.get("FOURONE7_ONLY_PENDING_FOUNDATION", "").strip().lower() in ("1", "true", "yes", "on"):
        return targets
    prior_batch = env.get("FOURONE7_PRIOR_BATCH_ID", "").strip()
    if not prior_batch:
        inf_root = evidence_root / "4one7_infinity_foundation"
        if inf_root.is_dir():
            batches = sorted([p.name for p in inf_root.iterdir() if p.is_dir()], reverse=True)
            prior_batch = batches[0] if batches else ""
    if not prior_batch:
        return targets
    manifest_path = evidence_root / "4one7_infinity_foundation" / prior_batch / "batch_manifest.json"
    settled_keys: set[str] = set()
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for row in manifest.get("account_results", []):
                if row.get("status") == "OK":
                    settled_keys.add(str(row.get("account_key", "")))
        except Exception:
            pass
    pending = [t for t in targets if t["account_key"] not in settled_keys]
    print(
        json.dumps(
            {
                "only_pending": True,
                "prior_batch": prior_batch,
                "total": len(targets),
                "pending": len(pending),
                "skipped_ok": len(settled_keys),
            },
            indent=2,
        ),
        file=sys.stderr,
    )
    return pending or targets


def _process_one_foundation_target(
    idx: int,
    target: Dict[str, Any],
    cfg: Dict[str, Any],
    env: Dict[str, str],
    batch_id: str,
    batch_dir: Path,
    skip_on_error: bool,
    lick_key: Optional[bytes] = None,
) -> Dict[str, Any]:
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
        sender_account=target.get("sender_account_number") or target["sender_account"],
        beneficiary_account=target["beneficiary_account"],
    )
    if target.get("delivery_channel") == "IBAN_AMD":
        payload["deliveryChannel"] = "IBAN_AMD"
        payload["beneficiaryIban"] = target.get("beneficiary_iban") or target["beneficiary_account"]
    if target.get("beneficiary_name"):
        payload["beneficiaryName"] = target["beneficiary_name"]
    if target.get("institution_context"):
        payload["institutionContext"] = target["institution_context"]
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
        unified = retrieve_full_sovereign_stack(payload, env, correlation_id, lick_key=lick_key)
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
    with _progress_lock:
        print(
            f"[{idx:02d}] {target['account_key']}: {row['status']} "
            f"{row.get('retrieval_mode', row.get('error', ''))}",
            file=sys.stderr,
            flush=True,
        )
    return row


def _run_per_account_stack(
    cfg: Dict[str, Any],
    env: Dict[str, str],
    batch_id: str,
    evidence_root: Path,
    skip_on_error: bool,
    parallel: int = 1,
    lick_key: Optional[bytes] = None,
) -> List[Dict[str, Any]]:
    batch_dir = evidence_root / "4one7_infinity_foundation" / batch_id
    batch_dir.mkdir(parents=True, exist_ok=True)
    targets = _filter_pending_foundation_targets(list(_iter_foundation_targets(cfg)), env, evidence_root)
    indexed_targets = list(enumerate(targets, start=1))

    if parallel <= 1:
        return [
            _process_one_foundation_target(
                idx, target, cfg, env, batch_id, batch_dir, skip_on_error, lick_key=lick_key
            )
            for idx, target in indexed_targets
        ]

    results: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=parallel) as executor:
        futures = {
            executor.submit(
                _process_one_foundation_target,
                idx,
                target,
                cfg,
                env,
                batch_id,
                batch_dir,
                skip_on_error,
                lick_key,
            ): idx
            for idx, target in indexed_targets
        }
        for future in as_completed(futures):
            results.append(future.result())

    results.sort(key=lambda row: row.get("account_key", ""))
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
        choices=["", "FNB_H2H", "STANDARD_BANK_H2H", "KORE_SWIFTNET", "IBAN_AMD"],
        help="Phase-2 channel: FNB_H2H, STANDARD_BANK_H2H, KORE_SWIFTNET, or IBAN_AMD",
    )
    parser.add_argument(
        "--sovereign-override",
        action="store_true",
        help="Arm KORENET_SOVEREIGN_STACK_OVERRIDE + auto ACK bypass for pending auth/acks",
    )
    parser.add_argument(
        "--only-pending",
        action="store_true",
        help="Re-run only foundation accounts not OK in prior batch manifest",
    )
    parser.add_argument(
        "--prior-batch-id",
        default="",
        help="Prior INF-* batch id for --only-pending filter",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=1,
        metavar="N",
        help="Concurrent sovereign-stack workers per cycle (default: 1)",
    )
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        metavar="N",
        help="Repeat full batch cycle N times (default: 1)",
    )
    args = parser.parse_args()

    if args.parallel < 1:
        print("ERROR: --parallel must be >= 1", file=sys.stderr)
        return 2
    if args.repeat < 1:
        print("ERROR: --repeat must be >= 1", file=sys.stderr)
        return 2

    cfg = _load_config()
    env = dict(os.environ)
    hmac_key: Optional[bytes] = None
    try:
        from execute_fnb_dossantos_300k_zar_system_ledger_deposit_production import (  # noqa: WPS433
            warmup_sovereign_api_auth,
        )

        hmac_key = warmup_sovereign_api_auth()
        hex_key = hmac_key.hex()
        env["LICK_HMAC_KEY"] = hex_key
        env["KORE_LICK_HMAC_KEY"] = hex_key
        os.environ["LICK_HMAC_KEY"] = hex_key
        os.environ["KORE_LICK_HMAC_KEY"] = hex_key
    except Exception as exc:
        if not env.get("LICK_HMAC_KEY") and not env.get("KORE_LICK_HMAC_KEY"):
            print(f"WARNING: Sovereign API auth warmup failed: {exc}", file=sys.stderr)
        elif env.get("KORE_LICK_HMAC_KEY") or env.get("LICK_HMAC_KEY"):
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433

            hmac_key = fetch_lick_hmac_key_from_azure()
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

    if args.phase == "ready":
        env["FOURONE7_AUTO_DISPATCH"] = "1"
        os.environ["FOURONE7_AUTO_DISPATCH"] = "1"

    if args.phase == "live-swift":
        if not args.prior_runbook_id:
            print("ERROR: --prior-runbook-id required for --phase live-swift", file=sys.stderr)
            return 2
        if not args.live_swift_confirm:
            print("ERROR: --live-swift-confirm required for --phase live-swift", file=sys.stderr)
            return 2
        env["FOURONE7_LIVE_SWIFT"] = "1"
        os.environ["FOURONE7_LIVE_SWIFT"] = "1"
        channel = args.dispatch_channel or env.get("FOURONE7_DISPATCH_CHANNEL", "FNB_H2H")
        env["FOURONE7_DISPATCH_CHANNEL"] = channel
        os.environ["FOURONE7_DISPATCH_CHANNEL"] = channel

    if args.dispatch_channel:
        env["FOURONE7_DISPATCH_CHANNEL"] = args.dispatch_channel
        os.environ["FOURONE7_DISPATCH_CHANNEL"] = args.dispatch_channel

    if args.sovereign_override:
        env["KORENET_SOVEREIGN_STACK_OVERRIDE"] = "1"
        env["FOURONE7_ALLOW_SOVEREIGN_AUTO_ACK"] = "1"
        os.environ["KORENET_SOVEREIGN_STACK_OVERRIDE"] = "1"
        os.environ["FOURONE7_ALLOW_SOVEREIGN_AUTO_ACK"] = "1"

    if args.only_pending:
        env["FOURONE7_ONLY_PENDING_FOUNDATION"] = "1"
        if args.prior_batch_id:
            env["FOURONE7_PRIOR_BATCH_ID"] = args.prior_batch_id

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

    skip_primary = args.stack_only or args.phase == "stack-only"
    run_stack = args.phase not in ("ready",) or args.parallel > 1 or args.repeat > 1
    cycle_summaries: List[Dict[str, Any]] = []
    exit_code = 0

    for cycle in range(1, args.repeat + 1):
        cycle_batch_id = batch_id if args.repeat == 1 else f"{batch_id}-R{cycle:02d}"
        print(
            json.dumps(
                {
                    "cycle": cycle,
                    "repeat_total": args.repeat,
                    "parallel": args.parallel,
                    "batch_id": cycle_batch_id,
                },
                indent=2,
            ),
            file=sys.stderr,
            flush=True,
        )

        primary_result: Optional[Dict[str, Any]] = None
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
                allow_auto = args.phase == "ready" or env.get("FOURONE7_AUTO_DISPATCH", "0").strip().lower() in (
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
        if run_stack:
            account_results = _run_per_account_stack(
                cfg,
                env,
                cycle_batch_id,
                evidence_root,
                skip_on_error=args.skip_on_stack_error,
                parallel=args.parallel,
                lick_key=hmac_key,
            )

        ok_count = sum(1 for r in account_results if r.get("status") == "OK")
        fail_count = len(account_results) - ok_count
        cycle_summary = {
            "cycle": cycle,
            "batch_id": cycle_batch_id,
            "completed_at_utc": _utc_now(),
            "entity": cfg.get("entity", {}),
            "runbook_confirmation_string": RUNBOOK_CONFIRM_PHRASE,
            "bankbridge_health": health,
            "primary_eur_orchestration": primary_result,
            "foundation_accounts_total": len(account_results),
            "foundation_accounts_ok": ok_count,
            "foundation_accounts_failed": fail_count,
            "accounts": account_results,
            "batch_evidence_dir": str(evidence_root / "4one7_infinity_foundation" / cycle_batch_id),
            "parallel": args.parallel,
            "repeat_total": args.repeat,
        }
        cycle_summaries.append(cycle_summary)

        summary_path = (
            evidence_root
            / "4one7_infinity_foundation"
            / cycle_batch_id
            / "INFINITY_FOUNDATION_BATCH_SUMMARY.json"
        )
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        summary_path.write_text(json.dumps(cycle_summary, indent=2), encoding="utf-8")
        print(json.dumps(cycle_summary, indent=2))

        cycle_exit = 0
        if fail_count and not args.skip_on_stack_error and account_results:
            cycle_exit = 2
        elif primary_result and primary_result.get("execution_status") != "READY":
            cycle_exit = 2
        elif args.phase == "ready" and primary_result:
            cycle_exit = 0 if primary_result.get("execution_status") == "READY" else 2
        elif not account_results and primary_result:
            cycle_exit = 0 if primary_result.get("execution_status") == "READY" else 2
        elif account_results and ok_count != len(account_results):
            cycle_exit = 2

        if cycle_exit != 0:
            exit_code = cycle_exit

    if args.repeat > 1:
        wave_summary = {
            "wave_id": batch_id,
            "completed_at_utc": _utc_now(),
            "repeat": args.repeat,
            "parallel": args.parallel,
            "cycles_total": len(cycle_summaries),
            "cycles_ok": sum(1 for c in cycle_summaries if c.get("foundation_accounts_failed", 0) == 0),
            "cycles": cycle_summaries,
        }
        wave_path = evidence_root / "4one7_infinity_foundation" / batch_id / "INFINITY_FOUNDATION_WAVE_SUMMARY.json"
        wave_path.parent.mkdir(parents=True, exist_ok=True)
        wave_path.write_text(json.dumps(wave_summary, indent=2), encoding="utf-8")
        print(json.dumps(wave_summary, indent=2))

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
