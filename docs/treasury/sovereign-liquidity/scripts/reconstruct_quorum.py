"""Reconstruct sovereign liquidity quorum evidence from APPROVAL_PLAYBOOK (non-executable)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "evidence/sovereign-liquidity"
SIGNATURES = EVIDENCE / "signatures"

POLICY_VERSION = "1.0.0"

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
        "artifacts": ["multisig-roster-v1.json", "key-ceremony-log"],
    },
    "E7": {
        "roles": ["Commander", "Treasurer"],
        "artifacts": ["go-live-arming-v1.json"],
    },
}

PHASE_QUORUM_DOC = {
    "status": "TEMPLATE",
    "policyVersion": POLICY_VERSION,
    "source": "docs/treasury/sovereign-liquidity/APPROVAL_PLAYBOOK.md section 3",
    "globalQuorum": "2-of-3",
    "sameRoleDoubleSignProhibited": True,
    "phases": {
        "A": {
            "minimumQuorum": PHASE_QUORUM["phase-a"],
            "jointCheckpoints": ["A8"],
        },
        "B": {
            "minimumQuorum": PHASE_QUORUM["phase-b"],
            "jointCheckpoints": [],
        },
        "C": {
            "minimumQuorum": PHASE_QUORUM["phase-c"],
            "jointCheckpoints": [],
        },
        "D": {
            "minimumQuorum": PHASE_QUORUM["phase-d"],
            "jointCheckpoints": [],
        },
        "E": {
            "minimumQuorum": PHASE_QUORUM["phase-e"],
            "jointCheckpoints": ["E7"],
        },
    },
    "jointCheckpoints": JOINT_CHECKPOINTS,
}


def _multisig_roster() -> dict:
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


def main() -> None:
    SIGNATURES.mkdir(parents=True, exist_ok=True)

    phase_quorum_path = SIGNATURES / "phase-quorum-v1.json"
    roster_path = SIGNATURES / "multisig-roster-v1.json"

    phase_quorum_path.write_text(
        json.dumps(PHASE_QUORUM_DOC, indent=2) + "\n", encoding="utf-8"
    )
    roster_path.write_text(json.dumps(_multisig_roster(), indent=2) + "\n", encoding="utf-8")
    approval_count = _update_approval_records()

    print(f"Wrote {phase_quorum_path.relative_to(ROOT)}")
    print(f"Wrote {roster_path.relative_to(ROOT)}")
    print(f"Updated {approval_count} approval records with requiredQuorum")


if __name__ == "__main__":
    main()
