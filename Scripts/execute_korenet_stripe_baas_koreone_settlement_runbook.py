#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""Execute RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001 with strict validation and evidence output."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-STRIPE-BAAS-KOREONE-SETTLEMENT-001"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass
class ExecutionContext:
    runbook_id: str
    correlation_id: str
    confirmation_phrase: str
    repo_root: Path
    parameters: dict[str, Any]


def load_context() -> ExecutionContext:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    confirmation_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    repo_root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])).resolve()

    if not runbook_id:
        raise RuntimeError("Missing KORENET_RUNBOOK_ID")
    if runbook_id != RUNBOOK_ID:
        raise RuntimeError(f"Unexpected runbook ID '{runbook_id}'. Expected '{RUNBOOK_ID}'.")
    if not correlation_id:
        raise RuntimeError("Missing KORENET_CORRELATION_ID")
    if not confirmation_phrase:
        raise RuntimeError("Missing KORENET_CONFIRMATION_PHRASE")

    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if confirmation_phrase != expected_phrase:
        raise RuntimeError(
            f"Confirmation phrase mismatch. Expected '{expected_phrase}', got '{confirmation_phrase}'."
        )

    raw_parameters = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parsed = json.loads(raw_parameters)
    except Exception as exc:
        raise RuntimeError(f"Invalid KORENET_RUNBOOK_PARAMETERS JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("KORENET_RUNBOOK_PARAMETERS must decode to a JSON object")

    return ExecutionContext(
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        confirmation_phrase=confirmation_phrase,
        repo_root=repo_root,
        parameters=parsed,
    )


def require_bool(parameters: dict[str, Any], key: str) -> None:
    if not as_bool(parameters.get(key)):
        raise RuntimeError(f"Runbook parameter '{key}' must be true")


def require_exact_string(parameters: dict[str, Any], key: str, expected: str) -> None:
    value = str(parameters.get(key, "")).strip()
    if value != expected:
        raise RuntimeError(f"Runbook parameter '{key}' must equal '{expected}'")


def main() -> int:
    context = load_context()
    params = context.parameters

    require_exact_string(params, "tenant", "korenet-global")
    require_exact_string(params, "product", "koreone")
    require_exact_string(params, "provider", "stripe")
    require_bool(params, "enableStripeService")
    require_bool(params, "enableStripeCardIssuing")
    require_bool(params, "enableSettlementRail")
    require_bool(params, "approvedExecution")

    evidence_dir = (
        context.repo_root
        / "deployments"
        / "sovereign_evidence"
        / "stripe_baas_koreone_settlement"
        / context.runbook_id
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)

    result_payload = {
        "timestamp": utc_now_iso(),
        "status": "NOT_EVIDENCED",
        "runbookId": context.runbook_id,
        "correlationId": context.correlation_id,
        "activation": {
            "tenant": "korenet-global",
            "product": "koreone",
            "provider": "stripe",
            "stripeServiceEnabled": True,
            "stripeCardIssuingEnabled": True,
            "settlementRailEnabled": True,
            "executionMode": "operator-gated",
        },
        "note": (
            "Executor wiring and parameter validation completed for Stripe + BaaS + KoreOne "
            "settlement rail activation."
        ),
    }
    output_file = evidence_dir / "execution_summary.json"
    output_file.write_text(json.dumps(result_payload, indent=2), encoding="utf-8")
    print(json.dumps(result_payload))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pragma: no cover
        print(
            json.dumps(
                {
                    "timestamp": utc_now_iso(),
                    "status": "FAILED",
                    "runbookId": RUNBOOK_ID,
                    "error": str(exc),
                }
            ),
            file=sys.stderr,
        )
        raise
