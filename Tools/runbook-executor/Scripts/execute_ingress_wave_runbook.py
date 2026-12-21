#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""Execute (or dry-verify) ingress wave runbook payloads.

This script is intentionally conservative:
- It validates operator-provided artifacts and parameters.
- It writes immutable execution evidence.
- It does NOT mutate cluster ingress resources directly.

State-changing ingress operations remain explicitly operator-driven via the
approved execution sheets and guarded procedures.
"""

from __future__ import annotations

import csv
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


@dataclass
class RunbookContext:
    runbook_id: str
    correlation_id: str
    confirmation_phrase: str
    repo_root: Path
    parameters: dict[str, Any]

    @property
    def dry_run(self) -> bool:
        return parse_bool(self.parameters.get("dryRun") or self.parameters.get("dry_run"), False)

    @property
    def approved_execution(self) -> bool:
        return parse_bool(
            self.parameters.get("approvedExecution") or self.parameters.get("approved_execution"),
            False,
        )


def load_context() -> RunbookContext:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    confirmation_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    repo_root = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])).resolve()

    raw_parameters = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(raw_parameters)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must decode to a JSON object")
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"Invalid KORENET_RUNBOOK_PARAMETERS payload: {exc}") from exc

    if not runbook_id:
        raise RuntimeError("Missing KORENET_RUNBOOK_ID")
    if not correlation_id:
        raise RuntimeError("Missing KORENET_CORRELATION_ID")
    if not confirmation_phrase:
        raise RuntimeError("Missing KORENET_CONFIRMATION_PHRASE")

    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if confirmation_phrase != expected_phrase:
        raise RuntimeError(
            "Confirmation phrase mismatch. "
            f"Expected '{expected_phrase}', got '{confirmation_phrase}'."
        )

    return RunbookContext(
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        confirmation_phrase=confirmation_phrase,
        repo_root=repo_root,
        parameters=parameters,
    )


def resolve_artifact_path(repo_root: Path, artifact: str) -> Path:
    candidate = Path(artifact)
    if candidate.is_absolute():
        return candidate
    return (repo_root / candidate).resolve()


def validate_sheet(sheet_path: Path) -> dict[str, Any]:
    if not sheet_path.exists():
        raise RuntimeError(f"Artifact not found: {sheet_path}")

    required_columns = {
        "host",
        "phase",
        "execution_state",
        "forward_wave",
        "forward_slot",
        "rollback_wave",
        "rollback_slot",
        "ingress_objects",
    }

    with sheet_path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        if reader.fieldnames is None:
            raise RuntimeError("Artifact CSV has no header row")

        missing = sorted(col for col in required_columns if col not in reader.fieldnames)
        if missing:
            raise RuntimeError(f"Artifact missing required columns: {', '.join(missing)}")

        rows = list(reader)

    if not rows:
        raise RuntimeError("Artifact CSV is empty")

    scheduled_rows = [row for row in rows if str(row.get("execution_state", "")).strip().lower() == "scheduled"]
    p0_rows = [row for row in scheduled_rows if str(row.get("phase", "")).strip().lower().startswith("p0")]

    return {
        "rowsTotal": len(rows),
        "rowsScheduled": len(scheduled_rows),
        "rowsP0": len(p0_rows),
        "firstHosts": [row.get("host", "") for row in scheduled_rows[:10]],
        "columns": reader.fieldnames,
    }


def main() -> int:
    context = load_context()

    artifact = str(context.parameters.get("artifact", "")).strip()
    if not artifact:
        raise RuntimeError("Runbook parameters must include 'artifact'")

    if not context.approved_execution:
        raise RuntimeError("Runbook parameters must set approvedExecution=true")

    sheet_path = resolve_artifact_path(context.repo_root, artifact)
    summary = validate_sheet(sheet_path)

    evidence_root = (
        context.repo_root
        / "deployments"
        / "sovereign_evidence"
        / "ingress_wave_execution"
        / context.runbook_id
    )
    evidence_root.mkdir(parents=True, exist_ok=True)

    payload = {
        "runbookId": context.runbook_id,
        "correlationId": context.correlation_id,
        "timestamp": utc_now_iso(),
        "status": "COMPLETED_LOCAL",
        "mode": "DRY_RUN" if context.dry_run else "OPERATOR_EXECUTION_READY",
        "artifact": {
            "path": str(sheet_path),
            **summary,
        },
        "note": (
            "Ingress wave runbook wiring validated. "
            "This executor records readiness evidence and does not mutate ingress resources directly."
        ),
    }

    (evidence_root / "execution_summary.json").write_text(
        json.dumps(payload, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(payload, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # pragma: no cover
        err_payload = {
            "timestamp": utc_now_iso(),
            "status": "FAILED",
            "error": str(exc),
        }
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        raise
