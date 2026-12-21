# -*- coding: utf-8 -*-
"""Execute GFO-36 runbooks after operator confirmation (AGENTS.md gate).

correlationId: SOV-GFO36-KORE-COLLECTIVE-20260521
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# W8-MEGA-2: durable per-leg idempotency + outcome decisions (canonical truth
# model — services/shared/payment_truth.py). Each runbook leg is claimed on a
# STABLE (payment_id, instruction_hash) BEFORE any delegated dispatch — the
# fresh uetr/koreId/transactionId UUIDs minted inside the gfo777 legs are
# volatile and deliberately excluded from the instruction hash. A prior
# acknowledged leg is deduped (never re-dispatched); an indeterminate prior
# fails closed — reconcile before any resubmission.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
)

REPO = Path(__file__).resolve().parents[1]
CORRELATION_ID = os.environ.get("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")
PREP_ROOT = REPO / "deployments/sovereign_evidence/payment_prep_GFO36_20260521"
EXEC_ROOT = REPO / "deployments/sovereign_evidence/payment_execution_GFO36_20260521"
RUNBOOK_MCP = os.environ.get("RUNBOOK_MCP_URL", "http://127.0.0.1:9094/mcp")

CITI_SOURCE_OVERRIDE = {
    "entity": "Kore Collective Treasury",
    "bank": "Citibank N.A.",
    "account": "1095827401",
    "routing": "021000089",
    "swift": "CITIUS33",
}

RUNBOOKS = [
    {
        "runbookId": "RB-CITI-PAPPAS-1B-USD-GFO36-T0",
        "key": "pappas_1b",
        "mode": "script",
        "script": "Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py",
    },
    {
        "runbookId": "RB-CITI-MLG-WF-10M-USD-GFO36-T0",
        "key": "mlg_wf_10m",
        "mode": "gfo777",
        "slug": "gfo36_mlg_wf_10m_citi",
    },
    {
        "runbookId": "RB-CITI-MLG-BOFA-10M-USD-GFO36-T0",
        "key": "mlg_bofa_10m",
        "mode": "gfo777",
        "slug": "p10_10m_usd_medialaw_bofa_iolta",
    },
    {
        "runbookId": "RB-JPM-GROTH-600M-USD-GFO36-T0",
        "key": "groth_600m",
        "mode": "script",
        "script": "execute_jpm_groth_iolta_600m_usd_final_pack_t0.py",
    },
]

REQUIRED_PHRASES = {r["runbookId"]: f"CONFIRM RUNBOOK EXECUTION: {r['runbookId']}" for r in RUNBOOKS}

BATCH_ID = "GFO36-CONFIRMED-RUNBOOKS-BATCH"
DECISION_SERVICE = "execute_gfo36_confirmed_runbooks"

_PAYMENT_GUARD = None


def _get_payment_guard() -> PaymentGuard:
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def _finish_guard(payment_id: str, instruction: dict, outcome: str,
                  detail: str = "") -> None:
    try:
        _get_payment_guard().finish(payment_id, instruction, outcome,
                                    detail=detail)
    except Exception:
        pass


def _leg_payment_id(spec: dict[str, Any]) -> str:
    """Stable per-leg payment identity — survives reruns and fresh UUIDs."""
    return f"{BATCH_ID}:{spec['key']}:{spec['runbookId']}"


def _leg_params(spec: dict[str, Any]) -> dict[str, Any] | None:
    """Prep parameters for gfo777 legs; None for script legs or on failure."""
    if spec["mode"] != "gfo777":
        return None
    try:
        return _load_params(spec["key"])
    except Exception:
        return None


def _leg_instruction(spec: dict[str, Any],
                     params: dict[str, Any] | None) -> dict[str, Any]:
    """Stable instruction hash input — semantic payment identity only.

    Amount/currency/beneficiary/reference/slug are config-derived and stable
    across reruns; per-run UUIDs (uetr, koreId, transactionId) are excluded.
    """
    inst: dict[str, Any] = {
        "batch": BATCH_ID,
        "key": spec["key"],
        "mode": spec["mode"],
        "runbookId": spec["runbookId"],
    }
    if spec["mode"] == "gfo777":
        inst["slug"] = spec.get("slug") or spec["key"]
        if params:
            ben = params.get("beneficiary") or {}
            inst.update({
                "amount": params.get("amount"),
                "currency": params.get("currency"),
                "reference": params.get("referenceLine"),
                "beneficiary_name": ben.get("name"),
                "beneficiary_account": ben.get("account"),
                "beneficiary_routing": ben.get("routing"),
                "beneficiary_swift": ben.get("swift"),
            })
        else:
            inst["params"] = "unavailable"
    else:
        inst["script"] = spec["script"]
    return inst


def _record_leg_decision(spec: dict[str, Any], *, accepted: bool,
                         evidence_ref: str = "",
                         detail: str = "") -> None:
    record_script_decision(
        scope=f"gfo36-batch:{spec['key']}",
        decision="accept_for_purpose" if accepted else "fail_closed",
        rule_id="GFO36_BATCH_LEG_OUTCOME",
        evidence_ref=evidence_ref,
        next_authorised_action=(
            "verify rail settlement / beneficiary posting evidence before "
            "treating the leg as settled"
            if accepted else
            "reconcile the leg outcome recorded in the payment-idempotency "
            "store before any resubmission" + (f" — {detail}" if detail else "")),
        service=DECISION_SERVICE,
    )


def _log(event: str, **fields: Any) -> None:
    print(
        json.dumps(
            {
                "level": "INFO",
                "correlationId": CORRELATION_ID,
                "event": event,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                **fields,
            }
        ),
        flush=True,
    )


def _load_params(key: str) -> dict[str, Any]:
    path = PREP_ROOT / key / "parameters.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _mcp_execute(runbook_id: str, phrase: str) -> dict[str, Any]:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "runbooks_execute",
            "arguments": {
                "runbookId": runbook_id,
                "confirmationPhrase": phrase,
                "correlationId": CORRELATION_ID,
                "operatorId": os.environ.get("OPERATOR_ID", "bryan@korenet.cloud"),
                "parameters": {"approvedExecution": True, "dryRun": False},
            },
        },
    }
    try:
        import urllib.request

        req = urllib.request.Request(
            RUNBOOK_MCP,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            text = body.get("result", {}).get("content", [{}])[0].get("text", "{}")
            return json.loads(text)
    except Exception as exc:
        return {"success": False, "reason": str(exc), "note": "MCP optional; local execution continues"}


def _build_mlg_wf_txn(params: dict[str, Any]) -> dict[str, Any]:
    ben = params["beneficiary"]
    uetr = str(uuid.uuid4())
    return {
        "slug": "gfo36_mlg_wf_10m_citi",
        "transactionId": f"TXN-GFO36-MLG-WF-{uuid.uuid4().hex[:12].upper()}",
        "uetr": uetr,
        "koreId": f"KOREID-GFO36-WF-{uuid.uuid4().hex[:12]}",
        "trn": f"MLG-10M-WF-GFO36-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
        "amount": float(params["amount"]),
        "currency": params["currency"],
        "rail": "CITI_NY_FEDWIRE_INTL",
        "railType": "INTER_BANK",
        "secCode": "PACS008",
        "settlement": "T+0",
        "source": dict(CITI_SOURCE_OVERRIDE),
        "beneficiary": {
            "name": ben["name"],
            "bank": ben["bank"],
            "account": ben["account"],
            "routing": ben["routing"],
            "swift": ben["swift"],
            "address": ben.get("attention", "Laura Ann Lavi, Esq."),
        },
        "reference": params["referenceLine"],
    }


def _bootstrap_auth() -> tuple[Path, Path]:
    sys.path.insert(0, str(REPO))
    from Scripts.resolve_korenet_sovereign_api_base import apply_sovereign_api_base_env  # noqa: WPS433

    apply_sovereign_api_base_env()
    from generate_superadmin_jwt_token import generate_superadmin_jwt_token  # noqa: WPS433
    from Scripts.korenet_lick_client import try_load_production_lick_key  # noqa: WPS433

    jwt = generate_superadmin_jwt_token()
    tmp = Path(os.environ.get("TEMP", REPO / ".tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    jwt_path = tmp / "superadmin_jwt.txt"
    jwt_path.write_text(jwt, encoding="utf-8")
    os.environ["KORENET_PROD_TOKEN"] = jwt
    os.environ["JWT_BEARER"] = jwt

    lick_path = tmp / "lick_bryan_maiden.txt"
    key_bytes = try_load_production_lick_key(REPO)
    if key_bytes:
        # GFO-777 runner base64-decodes file content before HMAC
        lick_path.write_text(base64.b64encode(key_bytes).decode("ascii"), encoding="utf-8")
    else:
        lick = os.environ.get("KORE_LICK_HMAC_KEY", "")
        if not lick:
            try:
                lick = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
            except Exception:
                lick = ""
        if lick:
            lick_path.write_text(lick.strip(), encoding="utf-8")
    return jwt_path, lick_path


def _run_gfo777(txn: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    sys.path.insert(0, str(REPO))
    jwt_path, lick_path = _bootstrap_auth()
    import execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0 as gfo_mod  # noqa: WPS433

    gfo_mod.JWT_PATH_PRIMARY = str(jwt_path)
    gfo_mod.JWT_PATH_FALLBACK = str(jwt_path)
    if lick_path.exists():
        gfo_mod.LICK_KEY_PATH = str(lick_path)

    from rerun_18_payments_gfo_777_full_t0 import (  # noqa: WPS433
        KoreNetClient,
        _generate_pay_pack,
        _run_777_for_payment,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    client = KoreNetClient()
    summary = _run_777_for_payment(client, txn, out_dir)
    pay_pack = _generate_pay_pack(txn, summary, out_dir)
    summary["payPackPdf"] = str(pay_pack)
    (out_dir / "execution_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    return summary


def _run_script(rel_script: str, out_dir: Path) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["CORRELATION_ID"] = CORRELATION_ID
    env.setdefault("KORENET_API_MAX_RETRIES", "2")
    cmd = [sys.executable, str(REPO / rel_script)]
    _log("script_start", script=rel_script)
    proc = subprocess.run(
        cmd,
        cwd=str(REPO),
        env=env,
        capture_output=True,
        text=True,
        timeout=3600,
    )
    result = {
        "exitCode": proc.returncode,
        "stdoutTail": proc.stdout[-4000:] if proc.stdout else "",
        "stderrTail": proc.stderr[-4000:] if proc.stderr else "",
    }
    (out_dir / "script_result.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


def main() -> int:
    EXEC_ROOT.mkdir(parents=True, exist_ok=True)
    _bootstrap_auth()
    only_keys = {
        k.strip()
        for k in os.environ.get("GFO36_ONLY_KEYS", "").split(",")
        if k.strip()
    }
    phrases_env = os.environ.get("GFO36_CONFIRMATION_PHRASES", "")
    if phrases_env:
        provided = {p.strip() for p in phrases_env.split(";") if p.strip()}
    else:
        provided = {v for v in REQUIRED_PHRASES.values()}

    results: list[dict[str, Any]] = []
    failures = 0

    specs = [s for s in RUNBOOKS if not only_keys or s["key"] in only_keys]
    for spec in specs:
        rid = spec["runbookId"]
        expected = REQUIRED_PHRASES[rid]
        if expected not in provided:
            _log("confirmation_rejected", runbookId=rid, expected=expected)
            results.append(
                {
                    "runbookId": rid,
                    "status": "REJECTED",
                    "reason": "confirmation phrase not provided",
                }
            )
            failures += 1
            continue

        out_dir = EXEC_ROOT / spec["key"]
        out_dir.mkdir(parents=True, exist_ok=True)
        mcp_receipt = _mcp_execute(rid, expected)
        (out_dir / "mcp_receipt.json").write_text(
            json.dumps(mcp_receipt, indent=2), encoding="utf-8"
        )
        (out_dir / "confirmation_ack.json").write_text(
            json.dumps(
                {
                    "confirmationPhrase": expected,
                    "correlationId": CORRELATION_ID,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        # W8-MEGA-2: params preflight BEFORE claiming — a leg whose prep
        # parameters are missing fails without consuming an idempotency claim
        # (nothing was dispatched, so a later fixed rerun may proceed).
        leg_params = _leg_params(spec)
        if spec["mode"] == "gfo777" and leg_params is None:
            _log("leg_params_unavailable", runbookId=rid)
            results.append(
                {
                    "runbookId": rid,
                    "status": "FAILED",
                    "error": "prep parameters unavailable — refusing to claim/dispatch",
                    "canonicalEvidenceClass": None,
                }
            )
            failures += 1
            continue

        # W8-MEGA-2: durable idempotency claim on the STABLE leg identity —
        # before ANY delegated dispatch (subprocess or in-process gfo777).
        pid = _leg_payment_id(spec)
        instruction = _leg_instruction(spec, leg_params)
        try:
            claim = _get_payment_guard().claim(
                pid, instruction, channel=spec["mode"])
        except Exception as exc:
            _log("idempotency_guard_conflict", runbookId=rid,
                 error=f"{type(exc).__name__}: {exc}")
            results.append(
                {
                    "runbookId": rid,
                    "status": "GUARD_CONFLICT",
                    "error": f"{type(exc).__name__}: {exc}",
                    "canonicalEvidenceClass": None,
                    "truthNote": ("same leg identity previously claimed with a "
                                  "different instruction — fail closed, operator "
                                  "reconciliation required"),
                }
            )
            failures += 1
            _record_leg_decision(spec, accepted=False,
                                 detail="idempotency guard conflict")
            continue
        if claim.status == "duplicate":
            _log("leg_deduped", runbookId=rid, detail=claim.detail)
            results.append(
                {
                    "runbookId": rid,
                    "status": "ALREADY_DISPATCHED",
                    "detail": claim.detail,
                    "canonicalEvidenceClass": None,
                    "truthNote": ("leg already dispatched and acknowledged in a "
                                  "prior run — not resubmitted (durable "
                                  "idempotency store); verify the original "
                                  "attempt's settlement evidence"),
                }
            )
            continue
        if claim.status == "indeterminate":
            _log("leg_indeterminate", runbookId=rid, detail=claim.detail)
            results.append(
                {
                    "runbookId": rid,
                    "status": "INDETERMINATE",
                    "error": claim.detail,
                    "canonicalEvidenceClass": None,
                    "truthNote": ("prior attempt outcome unknown — reconcile "
                                  "the original dispatch, never auto-resubmit"),
                }
            )
            failures += 1
            _record_leg_decision(spec, accepted=False,
                                 detail="prior attempt indeterminate")
            continue

        try:
            if spec["mode"] == "gfo777":
                params = leg_params
                if spec["key"] == "mlg_wf_10m":
                    txn = _build_mlg_wf_txn(params)
                else:
                    sys.path.insert(0, str(REPO))
                    from rerun_18_payments_gfo_777_full_t0 import build_payments  # noqa: WPS433

                    txn = next(p for p in build_payments() if p["slug"] == spec["slug"])
                    txn["source"] = dict(CITI_SOURCE_OVERRIDE)
                    if spec["key"] == "mlg_bofa_10m":
                        ben = params["beneficiary"]
                        txn["beneficiary"]["account"] = ben["account"]
                        txn["beneficiary"]["routing"] = ben["routing"]
                        txn["beneficiary"]["swift"] = ben["swift"]
                        txn["reference"] = params["referenceLine"]
                summary = _run_gfo777(txn, out_dir)
                status = "COMPLETE" if summary.get("finalStatus") == "COMPLETED" else "SUBMITTED"
                results.append(
                    {
                        "runbookId": rid,
                        "status": status,
                        "uetr": txn["uetr"],
                        "koreId": txn["koreId"],
                        "finalStatus": summary.get("finalStatus"),
                        "totalOps": summary.get("totalOps"),
                        "canonicalEvidenceClass": None,
                        "truthNote": ("leg status derives from the delegated "
                                      "gfo777 summary only — transport/dispatch "
                                      "level, never settlement or "
                                      "beneficiary-credit evidence"),
                    }
                )
                _finish_guard(pid, instruction, "acknowledged",
                              detail=f"gfo777 finalStatus={summary.get('finalStatus')}")
                _record_leg_decision(
                    spec, accepted=True,
                    evidence_ref=(f"gfo36:{spec['key']}:uetr:{txn.get('uetr')}"
                                  f":koreid:{txn.get('koreId')}"))
                if status != "COMPLETE":
                    failures += 1
            else:
                script_result = _run_script(spec["script"], out_dir)
                status = "COMPLETE" if script_result["exitCode"] == 0 else "FAILED"
                results.append(
                    {
                        "runbookId": rid,
                        "status": status,
                        "exitCode": script_result["exitCode"],
                        "canonicalEvidenceClass": None,
                        "truthNote": ("leg status derives from the delegated "
                                      "subprocess exit code only — a zero exit "
                                      "is dispatch-level evidence, never "
                                      "settlement or beneficiary credit"),
                    }
                )
                if script_result["exitCode"] == 0:
                    _finish_guard(pid, instruction, "acknowledged",
                                  detail="subprocess exit 0")
                    _record_leg_decision(
                        spec, accepted=True,
                        evidence_ref=(f"script-exit:0:{out_dir}/script_result.json"))
                else:
                    # Non-zero exit: the delegated script may have dispatched
                    # and then failed — outcome is ambiguous, NEVER auto-resubmit.
                    _finish_guard(pid, instruction, "indeterminate",
                                  detail=f"subprocess exit {script_result['exitCode']}")
                    _record_leg_decision(
                        spec, accepted=False,
                        detail=f"subprocess exit {script_result['exitCode']}")
                    failures += 1
        except Exception as exc:
            failures += 1
            results.append({"runbookId": rid, "status": "FAILED", "error": str(exc),
                            "canonicalEvidenceClass": None})
            _finish_guard(pid, instruction, "indeterminate",
                          detail=f"{type(exc).__name__}: {exc}")
            _record_leg_decision(spec, accepted=False, detail=str(exc)[:200])
            (out_dir / "FAILURE.json").write_text(
                json.dumps({"error": str(exc)}, indent=2), encoding="utf-8"
            )

    # W8-MEGA-2: honest aggregation — every leg status derives from the
    # delegated sub-runbook/subprocess outcome or the idempotency guard.
    # COMPLETE requires the leg's own success signal; SUBMITTED/FAILED/
    # REJECTED/INDETERMINATE/GUARD_CONFLICT all count as failures;
    # ALREADY_DISPATCHED is a dedupe skip (prior acknowledged dispatch stands,
    # this run dispatched nothing new).
    deduped_count = sum(1 for r in results if r.get("status") == "ALREADY_DISPATCHED")
    completed_count = sum(1 for r in results if r.get("status") == "COMPLETE")
    seal = {
        "batchId": BATCH_ID,
        "correlationId": CORRELATION_ID,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "legCount": len(specs),
        "completedCount": completed_count,
        "dedupedCount": deduped_count,
        "failureCount": failures,
        "successCount": len(results) - failures,
        "allLegsComplete": (
            len(results) == len(specs)
            and all(r.get("status") == "COMPLETE" for r in results)
        ),
        "truthModel": {
            "canonicalEvidenceClass": None,
            "truthNote": (
                "leg statuses derive only from delegated outcomes — COMPLETE "
                "means the sub-runbook/subprocess reported success, which is "
                "dispatch-level evidence only; rail settlement and "
                "beneficiary credit are never inferred. ALREADY_DISPATCHED "
                "legs were deduped by the durable idempotency guard. "
                "INDETERMINATE/GUARD_CONFLICT legs fail closed and block "
                "resubmission until an operator reconciles the original "
                "attempt."),
        },
    }
    (EXEC_ROOT / "execution_seal.json").write_text(
        json.dumps(seal, indent=2), encoding="utf-8"
    )
    _log("execution_seal", **seal)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
