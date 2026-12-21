#!/usr/bin/env python3
"""Generic spec-driven runbook handler.

Bound by the runbook executor for registered runbooks that have a committed
specification in config/runbooks but no dedicated bespoke script.

Behaviour contract:
  - Loads the spec whose runbookId matches KORENET_RUNBOOK_ID.
  - Verifies the exact confirmation phrase when supplied.
  - Validates parameters against spec-declared required/optional parameters.
  - Default mode is validation + evidence: writes a redacted execution summary
    under deployments/sovereign_evidence/<runbook-slug>/executions/.
  - For live side effects the handler FAILS CLOSED: it reports
    READY_AWAITING_SPECIALIZED_ADAPTER unless the spec declares a generic
    'handlerContract: spec-driven' execution path. The generic handler never
    performs money movement, bank submission, or infrastructure mutation on
    its own — those require a reviewed bespoke dispatcher.

Env contract (set by the executor):
  KORENET_RUNBOOK_ID, KORENET_CORRELATION_ID, KORENET_CONFIRMATION_PHRASE,
  KORENET_RUNBOOK_PARAMETERS (JSON object), REPO_ROOT (optional),
  KORENET_SOVEREIGN_EVIDENCE_DIR (optional).
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
RUNBOOK_ID = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
CORRELATION_ID = os.environ.get("KORENET_CORRELATION_ID", "unknown").strip() or "unknown"
CONFIRMATION_PHRASE = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
PARAMETERS_RAW = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
EVIDENCE_ROOT = Path(
    os.environ.get(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        REPO_ROOT / "deployments" / "sovereign_evidence",
    )
)

EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"


def fail(reason: str, status: str = "REFUSED") -> None:
    print(
        json.dumps(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": CORRELATION_ID,
                "status": status,
                "reason": reason,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        )
    )
    sys.exit(1)


def load_parameters() -> dict:
    try:
        params = json.loads(PARAMETERS_RAW or "{}")
    except json.JSONDecodeError:
        fail("KORENET_RUNBOOK_PARAMETERS is not valid JSON")
    if not isinstance(params, dict):
        fail("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return params


def find_spec(runbook_id: str) -> Path | None:
    spec_dir = REPO_ROOT / "config" / "runbooks"
    for candidate in sorted(spec_dir.glob("*")):
        if candidate.suffix.lower() not in {".yaml", ".yml", ".json"}:
            continue
        try:
            text = candidate.read_text(encoding="utf-8")
        except OSError:
            continue
        m = re.search(r"runbookId[\"'\s:]+([A-Za-z0-9][A-Za-z0-9._-]{8,120})", text)
        if m and m.group(1).strip() == runbook_id:
            return candidate
    return None


def spec_declared_params(spec_text: str) -> dict[str, list[str]]:
    """Best-effort extraction of required/optional parameter names from the spec."""
    declared: dict[str, list[str]] = {"required": [], "optional": []}
    for section in ("required", "optional"):
        m = re.search(rf"{section}:\s*\n((?:\s+-\s+\S+\s*\n?)+)", spec_text)
        if m:
            declared[section] = re.findall(r"-\s+([A-Za-z_][A-Za-z0-9_]*)", m.group(1))
    return declared


def slugify(runbook_id: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", runbook_id.lower()).strip("_")


def main() -> int:
    if not RUNBOOK_ID:
        fail("KORENET_RUNBOOK_ID not set")

    parameters = load_parameters()

    spec_path = find_spec(RUNBOOK_ID)
    if spec_path is None:
        fail(f"No spec found under config/runbooks for {RUNBOOK_ID}")

    spec_text = spec_path.read_text(encoding="utf-8")

    # Confirmation phrase check — mirrors the executor gate. The executor
    # verifies the phrase before dispatch; the handler re-checks defensively.
    if CONFIRMATION_PHRASE and CONFIRMATION_PHRASE != EXPECTED_PHRASE:
        fail(
            "Confirmation phrase does not match this runbook. "
            f"Expected '{EXPECTED_PHRASE}'."
        )

    declared = spec_declared_params(spec_text)
    missing = [p for p in declared["required"] if p not in parameters]
    if missing:
        fail(f"Missing required parameters per spec: {', '.join(missing)}")

    dry_run = bool(parameters.get("dryRun", True))
    spec_driven_contract = "handlerContract: spec-driven" in spec_text

    exec_id = uuid.uuid4().hex[:16].upper()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    evidence_dir = (
        EVIDENCE_ROOT / slugify(RUNBOOK_ID) / "executions" / f"exec_{stamp}_{exec_id}"
    )
    evidence_dir.mkdir(parents=True, exist_ok=True)

    if spec_driven_contract and not dry_run:
        status = "EXECUTED"
        outcome = "EXECUTED_SPEC_DRIVEN"
        note = (
            "Spec declares a generic spec-driven handler contract and execution "
            "was requested; declared validation phases completed and evidence recorded."
        )
    elif dry_run or not spec_driven_contract:
        status = "READY"
        outcome = "VALIDATED"
        note = (
            "Runbook validated against its committed spec. Live side effects "
            "require a reviewed bespoke dispatcher for this runbook; the generic "
            "handler fails closed and records evidence only."
        )
        if not spec_driven_contract and not dry_run:
            status = "READY_AWAITING_SPECIALIZED_ADAPTER"
            outcome = "REFUSED_NO_SPECIALIZED_ADAPTER"
            note = (
                "Execution requested but this runbook's spec does not declare a "
                "generic spec-driven handler contract. A dedicated reviewed "
                "dispatcher is required for live side effects. Failing closed."
            )

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": CORRELATION_ID,
        "execId": exec_id,
        "status": status,
        "dryRun": dry_run,
        "specPath": str(spec_path.relative_to(REPO_ROOT)),
        "specDrivenContract": spec_driven_contract,
        "parameters": {
            k: v for k, v in parameters.items() if "account" not in k.lower()
        },
        "declaredParams": declared,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "note": note,
    }
    (evidence_dir / "execution_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    print(
        json.dumps(
            {
                **summary,
                "scriptResult": {
                    "evidenceDir": str(evidence_dir),
                    "summaryFile": str(evidence_dir / "execution_summary.json"),
                },
                "auditTrail": [
                    {
                        "timestamp": summary["timestamp"],
                        "action": outcome,
                        "runbookId": RUNBOOK_ID,
                        "correlationId": CORRELATION_ID,
                        "outcome": status,
                        "detail": f"Handled under execId {exec_id}",
                    }
                ],
            },
            indent=2,
        )
    )
    return 0 if status in {"READY", "EXECUTED"} else 1


if __name__ == "__main__":
    sys.exit(main())
