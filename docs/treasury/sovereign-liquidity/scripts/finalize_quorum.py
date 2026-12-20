"""Finalize and seal sovereign liquidity quorum evidence (governance state change)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
_EVIDENCE_BASE = (
    Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", ""))
    if os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
    else (ROOT / "evidence")
)
EVIDENCE = _EVIDENCE_BASE / "sovereign-liquidity"
SIGNATURES = EVIDENCE / "signatures"
RUNBOOK_ID = "sovereign-liquidity-quorum-finalize-v1"
REQUIRED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
PRODUCTION_DEPLOY_RUNBOOK_ID = "sovereign-liquidity-production-deploy-v1"
PRODUCTION_DEPLOY_CONFIRMATION = (
    f"CONFIRM RUNBOOK EXECUTION: {PRODUCTION_DEPLOY_RUNBOOK_ID}"
)

JOINT_CHECKPOINTS = {
    "A8": ["A8-commander-approval.json", "A8-operator-approval.json"],
    "E7": ["E7-commander-approval.json", "E7-treasurer-approval.json"],
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _load_approvals() -> list[tuple[Path, dict]]:
    rows: list[tuple[Path, dict]] = []
    for path in SIGNATURES.rglob("*-approval.json"):
        rows.append((path, _read_json(path)))
    return rows


def _confirmation_ok(phrase: str) -> bool:
    return phrase.strip() == REQUIRED_CONFIRMATION


def _seal_confirmation_ok(phrase: str) -> bool:
    p = phrase.strip()
    return p == REQUIRED_CONFIRMATION or p == PRODUCTION_DEPLOY_CONFIRMATION


def _resolve_lick_key() -> bytes | None:
    try:
        if str(ROOT) not in __import__("sys").path:
            __import__("sys").path.insert(0, str(ROOT))
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        return fetch_lick_hmac_key_from_azure()
    except Exception:
        return None


def _quorum_sealable(roster: dict, quorum: dict) -> bool:
    roster_state = roster.get("quorumState")
    quorum_state = quorum.get("quorumState")
    if roster_state == "QUORUM_FORMED" and quorum_state == "QUORUM_FORMED":
        return True
    if roster_state == "SEALED" and quorum_state == "SEALED":
        return True
    return False


def _roster_ready(roster: dict) -> bool:
    slots = roster.get("roster", [])
    if len(slots) != 3:
        return False
    return all(slot.get("signerId") for slot in slots)


def FinalizeApprovalSet(*, correlation_id: str, confirmation_phrase: str) -> dict:
    if not _confirmation_ok(confirmation_phrase):
        return {
            "operation": "FinalizeApprovalSet",
            "result": "REJECTED",
            "reason": "confirmation_phrase_mismatch",
            "required": REQUIRED_CONFIRMATION,
        }

    approvals = _load_approvals()
    pending = [p.name for p, d in approvals if d.get("status") != "APPROVED"]
    if pending:
        return {
            "operation": "FinalizeApprovalSet",
            "result": "HOLD",
            "reason": "approvals_pending",
            "pendingCount": len(pending),
            "pendingSamples": pending[:10],
            "correlationId": correlation_id,
        }

    roster_path = SIGNATURES / "multisig-roster-v1.json"
    quorum_path = SIGNATURES / "phase-quorum-v1.json"
    roster = _read_json(roster_path)
    quorum = _read_json(quorum_path)

    if not _roster_ready(roster):
        return {
            "operation": "FinalizeApprovalSet",
            "result": "HOLD",
            "reason": "roster_signer_ids_missing",
            "detail": "Populate multisig-roster-v1.json signerId after key ceremony (A8)",
            "correlationId": correlation_id,
        }

    now = _utcnow()
    roster["quorumState"] = "QUORUM_FORMED"
    roster["status"] = "QUORUM_FORMED"
    roster["finalizedAt"] = now
    roster["correlationId"] = correlation_id
    _write_json(roster_path, roster)

    quorum["quorumState"] = "QUORUM_FORMED"
    quorum["status"] = "QUORUM_FORMED"
    quorum["finalizedAt"] = now
    quorum["correlationId"] = correlation_id
    quorum["approvalCount"] = len(approvals)
    _write_json(quorum_path, quorum)

    finalization_path = SIGNATURES / "approval-set-finalization-v1.json"
    payload = {
        "operation": "FinalizeApprovalSet",
        "result": "QUORUM_FORMED",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "finalizedAt": now,
        "approvalCount": len(approvals),
        "quorumRule": quorum.get("globalQuorum"),
        "spendable": False,
    }
    _write_json(finalization_path, payload)
    return payload


def SealQuorum(*, correlation_id: str, confirmation_phrase: str) -> dict:
    if not _seal_confirmation_ok(confirmation_phrase):
        return {
            "operation": "SealQuorum",
            "result": "REJECTED",
            "reason": "confirmation_phrase_mismatch",
            "required": REQUIRED_CONFIRMATION,
            "alsoAccepted": PRODUCTION_DEPLOY_CONFIRMATION,
        }

    roster_path = SIGNATURES / "multisig-roster-v1.json"
    quorum_path = SIGNATURES / "phase-quorum-v1.json"
    roster = _read_json(roster_path)
    quorum = _read_json(quorum_path)

    if not _quorum_sealable(roster, quorum):
        return {
            "operation": "SealQuorum",
            "result": "HOLD",
            "reason": "quorum_not_sealable",
            "detail": "Run FinalizeApprovalSet() after all approvals are APPROVED",
            "rosterState": roster.get("quorumState"),
            "quorumMapState": quorum.get("quorumState"),
            "correlationId": correlation_id,
        }

    pending = [p.name for p, d in _load_approvals() if d.get("status") != "APPROVED"]
    if pending:
        return {
            "operation": "SealQuorum",
            "result": "HOLD",
            "reason": "approvals_pending",
            "pendingCount": len(pending),
            "correlationId": correlation_id,
        }

    approvals = _load_approvals()
    prior_seal = (
        _read_json(SIGNATURES / "quorum-seal-v1.json")
        if (SIGNATURES / "quorum-seal-v1.json").is_file()
        else {}
    )
    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "sealedAt": _utcnow(),
        "approvalCount": len(approvals),
        "approvedCount": sum(1 for _, d in approvals if d.get("status") == "APPROVED"),
        "rosterSha256": hashlib.sha256(
            json.dumps(roster, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "phaseQuorumSha256": hashlib.sha256(
            json.dumps(quorum, sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "spendable": False,
    }
    if prior_seal.get("lickSignatureHex"):
        summary["reSealLick"] = True

    hmac_key = _resolve_lick_key()
    if hmac_key:
        from korenet_infrastructure.sovereign._evidence import seal_phase

        sealed = seal_phase(
            hmac_key, EVIDENCE, "sovereign-liquidity-quorum-sealed", summary
        )
        summary["lickSignatureHex"] = sealed.get("lick_signature_hex")
        summary["evidencePath"] = sealed.get("evidence_path")

    _write_json(SIGNATURES / "quorum-seal-v1.json", summary)
    now = summary["sealedAt"]
    roster["quorumState"] = "SEALED"
    roster["status"] = "SEALED"
    roster["sealedAt"] = now
    if summary.get("lickSignatureHex"):
        roster["lickSignatureHex"] = summary["lickSignatureHex"]
    _write_json(roster_path, roster)

    quorum["quorumState"] = "SEALED"
    quorum["status"] = "SEALED"
    quorum["sealedAt"] = now
    if summary.get("lickSignatureHex"):
        quorum["lickSignatureHex"] = summary["lickSignatureHex"]
    _write_json(quorum_path, quorum)

    summary["operation"] = "SealQuorum"
    summary["result"] = "SEALED"
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Sovereign liquidity quorum finalization"
    )
    parser.add_argument("action", choices=["finalize", "seal"])
    parser.add_argument(
        "--correlation-id", default=f"sl-quorum-finalize-{_utcnow()[:10]}"
    )
    parser.add_argument("--confirmation-phrase", required=True)
    args = parser.parse_args()

    if args.action == "finalize":
        result = FinalizeApprovalSet(
            correlation_id=args.correlation_id,
            confirmation_phrase=args.confirmation_phrase,
        )
    else:
        result = SealQuorum(
            correlation_id=args.correlation_id,
            confirmation_phrase=args.confirmation_phrase,
        )

    print(json.dumps(result, indent=2))
    if result.get("result") not in ("QUORUM_FORMED", "SEALED"):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
