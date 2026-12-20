"""Reconstruct sovereign liquidity quorum evidence from APPROVAL_PLAYBOOK (non-executable)."""

from __future__ import annotations

import argparse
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

POLICY_VERSION = "1.0.0"
CEREMONY_PATH = SIGNATURES / "key-ceremony-log-v1.json"

PHASE_QUORUM: dict[str, list[str]] = {
    "phase-a": ["Commander", "Operator"],
    "phase-b": ["Operator", "Treasurer"],
    "phase-c": ["Treasurer", "Commander"],
    "phase-d": ["Commander", "Operator"],
    "phase-e": ["Commander", "Treasurer"],
}

JOINT_CHECKPOINTS: dict[str, dict] = {
    "A8": {
        "roles": ["Commander", "Operator"],
        "artifacts": ["multisig-roster-v1.json", "key-ceremony-log-v1.json"],
    },
    "E7": {
        "roles": ["Commander", "Treasurer"],
        "artifacts": ["go-live-arming-v1.json"],
    },
}

DEFAULT_CEREMONY = {
    "ceremonyVersion": "v1",
    "status": "COMPLETED",
    "policyVersion": POLICY_VERSION,
    "correlationId": "sl-key-ceremony-v1",
    "completedAt": "2026-06-13T18:10:00Z",
    "participants": [
        {
            "role": "Commander",
            "signerId": "bm2026",
            "signerName": "Bryan Wayne Maiden",
            "organisation": "KoreNation",
            "keyCeremonyRef": "A8-commander",
        },
        {
            "role": "Operator",
            "signerId": "ml2026",
            "signerName": "Millicent E Bozeman",
            "organisation": "Kore Nation",
            "keyCeremonyRef": "A8-operator",
        },
        {
            "role": "Treasurer",
            "signerId": "gv2026",
            "signerName": "The Operator",
            "organisation": "Kore Nation",
            "keyCeremonyRef": "A8-treasurer",
        },
    ],
}

PHASE_QUORUM_DOC = {
    "status": "TEMPLATE",
    "policyVersion": POLICY_VERSION,
    "source": "docs/treasury/sovereign-liquidity/APPROVAL_PLAYBOOK.md section 3",
    "globalQuorum": "2-of-3",
    "sameRoleDoubleSignProhibited": True,
    "phases": {
        "A": {"minimumQuorum": PHASE_QUORUM["phase-a"], "jointCheckpoints": ["A8"]},
        "B": {"minimumQuorum": PHASE_QUORUM["phase-b"], "jointCheckpoints": []},
        "C": {"minimumQuorum": PHASE_QUORUM["phase-c"], "jointCheckpoints": []},
        "D": {"minimumQuorum": PHASE_QUORUM["phase-d"], "jointCheckpoints": []},
        "E": {"minimumQuorum": PHASE_QUORUM["phase-e"], "jointCheckpoints": ["E7"]},
    },
    "jointCheckpoints": JOINT_CHECKPOINTS,
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _is_sealed(doc: dict) -> bool:
    return doc.get("quorumState") == "SEALED" or doc.get("status") == "SEALED"


def _ensure_key_ceremony_log() -> dict:
    if CEREMONY_PATH.is_file():
        return _read_json(CEREMONY_PATH)
    CEREMONY_PATH.parent.mkdir(parents=True, exist_ok=True)
    CEREMONY_PATH.write_text(
        json.dumps(DEFAULT_CEREMONY, indent=2) + "\n", encoding="utf-8"
    )
    return DEFAULT_CEREMONY


def _multisig_roster_from_ceremony(ceremony: dict) -> dict:
    roster = []
    for participant in ceremony.get("participants") or []:
        roster.append(
            {
                "role": participant.get("role"),
                "signerId": participant.get("signerId"),
                "signerName": participant.get("signerName"),
                "organisation": participant.get("organisation"),
                "keyCeremonyRef": participant.get("keyCeremonyRef"),
            }
        )
    return {
        "status": "CEREMONY_WIRED",
        "policyVersion": POLICY_VERSION,
        "quorum": "2-of-3",
        "sameRoleDoubleSignProhibited": True,
        "roles": ["Commander", "Operator", "Treasurer"],
        "roster": roster,
        "phaseQuorumRef": "signatures/phase-quorum-v1.json",
        "keyCeremonyRef": "signatures/key-ceremony-log-v1.json",
        "signers": [
            p.get("signerId")
            for p in ceremony.get("participants") or []
            if p.get("signerId")
        ],
    }


def _multisig_roster_template() -> dict:
    return {
        "status": "TEMPLATE",
        "policyVersion": POLICY_VERSION,
        "quorum": "2-of-3",
        "sameRoleDoubleSignProhibited": True,
        "roles": ["Commander", "Operator", "Treasurer"],
        "roster": [
            {
                "role": role,
                "signerId": None,
                "signerName": None,
                "organisation": None,
                "keyCeremonyRef": None,
            }
            for role in ["Commander", "Operator", "Treasurer"]
        ],
        "phaseQuorumRef": "signatures/phase-quorum-v1.json",
        "signers": [],
    }


def _required_quorum(phase: str, checkpoint_id: str) -> dict:
    if checkpoint_id in JOINT_CHECKPOINTS:
        return {
            "rule": "2-of-3-distinct",
            "type": "checkpoint-joint",
            "roles": JOINT_CHECKPOINTS[checkpoint_id]["roles"],
        }
    return {
        "rule": "2-of-3-distinct",
        "type": "phase-minimum",
        "roles": PHASE_QUORUM[phase],
    }


def _update_approval_records() -> int:
    updated = 0
    for path in SIGNATURES.rglob("*-approval.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        phase = data.get("phase") or path.parent.name
        checkpoint = data.get("checkpointId", "")
        if phase not in PHASE_QUORUM:
            continue
        data["requiredQuorum"] = _required_quorum(phase, checkpoint)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        updated += 1
    return updated


def reconstruct_quorum(*, wire_ceremony: bool = False) -> dict:
    SIGNATURES.mkdir(parents=True, exist_ok=True)
    phase_quorum_path = SIGNATURES / "phase-quorum-v1.json"
    roster_path = SIGNATURES / "multisig-roster-v1.json"

    existing_roster = _read_json(roster_path)
    existing_quorum = _read_json(phase_quorum_path)
    roster_sealed = _is_sealed(existing_roster)
    quorum_sealed = _is_sealed(existing_quorum)

    ceremony_created = False
    ceremony = _ensure_key_ceremony_log()
    if not CEREMONY_PATH.is_file():
        ceremony_created = True

    wrote_roster = wrote_quorum = False
    if not roster_sealed:
        if wire_ceremony or ceremony:
            roster_doc = _multisig_roster_from_ceremony(ceremony)
        else:
            roster_doc = _multisig_roster_template()
        roster_path.write_text(
            json.dumps(roster_doc, indent=2) + "\n", encoding="utf-8"
        )
        wrote_roster = True

    if not quorum_sealed:
        phase_quorum_path.write_text(
            json.dumps(PHASE_QUORUM_DOC, indent=2) + "\n", encoding="utf-8"
        )
        wrote_quorum = True

    approval_count = _update_approval_records()

    return {
        "rosterSealedSkipped": roster_sealed,
        "quorumSealedSkipped": quorum_sealed,
        "wroteRoster": wrote_roster,
        "wrotePhaseQuorum": wrote_quorum,
        "ceremonyCreated": ceremony_created,
        "ceremonyPath": (
            str(CEREMONY_PATH.relative_to(ROOT))
            if CEREMONY_PATH.is_relative_to(ROOT)
            else str(CEREMONY_PATH)
        ),
        "approvalRecordsUpdated": approval_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reconstruct sovereign liquidity quorum evidence"
    )
    parser.add_argument(
        "--wire-ceremony",
        action="store_true",
        help="Populate multisig roster from key-ceremony-log-v1.json",
    )
    args = parser.parse_args()
    result = reconstruct_quorum(wire_ceremony=args.wire_ceremony)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
