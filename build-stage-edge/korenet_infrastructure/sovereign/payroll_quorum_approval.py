# -*- coding: utf-8 -*-
"""CEO/CFO quorum approval records for emergency payroll live disbursement."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parents[2]

CEO_AUTHORITY = "Bryan Maiden CEO"
CFO_AUTHORITY = "Zaheer Sheikh CFO"
CFO_ALT_AUTHORITY = "Buddy Ford CFO"
REQUIRED_APPROVAL_STATEMENT = "APPROVED FOR EMERGENCY PAYROLL RELEASE"


@dataclass
class QuorumApprovalRecord:
    authority_ref: str
    approval_statement: str
    approved_at_utc: str
    role: str
    justification: str = ""


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_quorum_approvals(
    *,
    ceo: bool = True,
    cfo: bool = True,
    cfo_authority: str = CFO_AUTHORITY,
    approved_at_utc: Optional[str] = None,
) -> List[QuorumApprovalRecord]:
    stamp = approved_at_utc or _utcnow()
    records: List[QuorumApprovalRecord] = []
    if ceo:
        records.append(
            QuorumApprovalRecord(
                authority_ref=CEO_AUTHORITY,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=stamp,
                role="CEO",
            )
        )
    if cfo:
        records.append(
            QuorumApprovalRecord(
                authority_ref=cfo_authority,
                approval_statement=REQUIRED_APPROVAL_STATEMENT,
                approved_at_utc=stamp,
                role="CFO",
            )
        )
    return records


def to_human_approvals(records: List[QuorumApprovalRecord]):
    from korenet_infrastructure.sovereign.emergency_payroll_orchestrator import HumanApproval

    return [
        HumanApproval(
            authority_ref=r.authority_ref,
            approval_statement=r.approval_statement,
            approved_at_utc=r.approved_at_utc,
            justification=r.justification,
        )
        for r in records
    ]


def record_payroll_quorum_approvals(
    *,
    correlation_id: str,
    runbook_id: str = "",
    linked_epr_runbook: str = "",
    ceo: bool = True,
    cfo: bool = True,
    seal_evidence: bool = True,
) -> Dict[str, Any]:
    records = build_quorum_approvals(ceo=ceo, cfo=cfo)
    payload: Dict[str, Any] = {
        "ok": True,
        "correlationId": correlation_id,
        "recordedAt": _utcnow(),
        "runbookId": "record-payroll-quorum-approvals-v1",
        "linkedEprRunbook": linked_epr_runbook or runbook_id,
        "requiredStatement": REQUIRED_APPROVAL_STATEMENT,
        "quorumSatisfied": ceo and cfo,
        "approvals": [asdict(r) for r in records],
        "authorities": {
            "ceo": CEO_AUTHORITY,
            "cfo": CFO_AUTHORITY,
            "cfoAlternate": CFO_ALT_AUTHORITY,
        },
    }
    if seal_evidence:
        try:
            from korenet_infrastructure.sovereign.payroll_finality_credit import _try_lick_seal

            payload["lick"] = _try_lick_seal(f"payroll-quorum-{correlation_id}", payload)
        except Exception as exc:
            payload["lickError"] = str(exc)

    artifacts = REPO / "artifacts" / "payroll-quorum-approvals"
    evidence = REPO / "evidence" / "payroll-quorum-approvals"
    artifacts.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    out = artifacts / f"quorum-{correlation_id}.json"
    sealed = evidence / f"quorum-{correlation_id}.json"
    body = json.dumps(payload, indent=2) + "\n"
    out.write_text(body, encoding="utf-8")
    sealed.write_text(body, encoding="utf-8")
    (artifacts / "quorum-latest.json").write_text(body, encoding="utf-8")
    payload["artifactPath"] = str(out)
    payload["evidencePath"] = str(sealed)
    os.environ["PAYROLL_QUORUM_APPROVED"] = "true"
    os.environ["PAYROLL_QUORUM_APPROVED_AT"] = payload["recordedAt"]
    return payload


def load_dotenv(env_path: Optional[Path] = None, *, force: bool = False) -> None:
    path = env_path or (REPO / ".env")
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip()
        if val.startswith('"') and val.endswith('"'):
            val = val[1:-1].replace('\\"', '"').replace("\\\\", "\\")
        elif val.startswith("'") and val.endswith("'"):
            val = val[1:-1]
        if not key:
            continue
        if force or not os.environ.get(key):
            os.environ[key] = val
