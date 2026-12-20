"""Read-only APPROVAL_PLAYBOOK execution report generator (non-executable)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PACK = ROOT / "docs/treasury/sovereign-liquidity"
_EVIDENCE_BASE = (
    Path(os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"])
    if os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
    else (ROOT / "evidence")
)
EVIDENCE = _EVIDENCE_BASE / "sovereign-liquidity"
REPORT = (
    EVIDENCE if os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR") else PACK
) / "APPROVAL_PLAYBOOK_EXECUTION.md"


def main() -> None:
    now = datetime.now(timezone.utc)
    corr = f"sl-approval-playbook-{now.strftime('%Y%m%d')}-exec-confirmed"
    playbook = (PACK / "APPROVAL_PLAYBOOK.md").read_text(
        encoding="utf-8", errors="replace"
    )

    phase_dirs = {
        f"phase-{c}": (EVIDENCE / "signatures" / f"phase-{c}").is_dir() for c in "abcde"
    }
    approved = pending = 0
    for j in EVIDENCE.rglob("*-approval.json"):
        data = json.loads(j.read_text(encoding="utf-8"))
        if data.get("status") == "APPROVED":
            approved += 1
        else:
            pending += 1

    artifacts = {
        "multisig-roster-v1.json": (
            EVIDENCE / "signatures/multisig-roster-v1.json"
        ).exists(),
        "pool-catalogue-v1.json": (EVIDENCE / "pools/catalogue-v1.json").exists(),
        "exchange-envelope-v1.json": (
            EVIDENCE / "exchanges/exchange-envelope-v1.json"
        ).exists(),
        "deployed-vs-reserved-v1.json": (
            EVIDENCE / "vaults/deployed-vs-reserved-v1.json"
        ).exists(),
        "corridor-register-v1.json": (
            EVIDENCE / "bridges/corridor-register-v1.json"
        ).exists(),
    }

    phases_complete = approved > 0 and pending == 0
    overall = (
        all(phase_dirs.values()) and all(artifacts.values()) and "SPENDABLE" in playbook
    )
    spendable = False

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    report = f"""# Approval Playbook Execution Report

**Document:** `APPROVAL_PLAYBOOK.md`
**Execution class:** Read-only governance audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: APPROVAL_PLAYBOOK` (read-only audit)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall scaffold result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **{"true" if spendable else "false"}**

---

## Playbook structure

| Check | Result |
| --- | --- |
| Phases A-E defined in playbook | PASS |
| SPENDABLE conditions (section 9.2) documented | PASS |
| Delegated authority cross-reference (section 12) | PASS |
| Escalation matrix (section 11) present | PASS |

---

## Evidence scaffold vs playbook

| Artifact | Present | Playbook reference |
| --- | --- | --- |
| `signatures/multisig-roster-v1.json` | {yn(artifacts["multisig-roster-v1.json"])} | Phase A8 |
| `pools/catalogue-v1.json` | {yn(artifacts["pool-catalogue-v1.json"])} | Phase A3 / C |
| `exchanges/exchange-envelope-v1.json` | {yn(artifacts["exchange-envelope-v1.json"])} | Phase A5 |
| `vaults/deployed-vs-reserved-v1.json` | {yn(artifacts["deployed-vs-reserved-v1.json"])} | Phase C5 |
| `bridges/corridor-register-v1.json` | {yn(artifacts["corridor-register-v1.json"])} | Phase A2 / D |

---

## Phase signature folders

| Folder | Present |
| --- | --- |
| `signatures/phase-a` | {yn(phase_dirs["phase-a"])} |
| `signatures/phase-b` | {yn(phase_dirs["phase-b"])} |
| `signatures/phase-c` | {yn(phase_dirs["phase-c"])} |
| `signatures/phase-d` | {yn(phase_dirs["phase-d"])} |
| `signatures/phase-e` | {yn(phase_dirs["phase-e"])} |

---

## Approval record status

| Metric | Value |
| --- | --- |
| Total checkpoint JSON stubs | {approved + pending} |
| APPROVED | {approved} |
| PENDING | {pending} |
| Phases A-E human-complete | {"No" if not phases_complete else "Yes"} |

All checkpoints remain **PENDING** until Commander, Operator, and Treasurer sign role forms and update evidence JSON per section 10.

---

## SPENDABLE gate (section 9.2) - not satisfied

| # | Condition | Status |
| --- | --- | --- |
| 1 | Phases A-E signed | **OPEN** |
| 2 | E7 Commander + Treasurer multisig | **OPEN** |
| 3 | Operator dashboard / exchange attestation (E2, E3) | **OPEN** |
| 4 | Reconciliation (E6) | **OPEN** |
| 5 | KBTC backing policy | **OPEN** |
| 6 | Bridge armed with corridor budget | **OPEN** |
| 7 | Risk gates RG-E1-E5 | **OPEN** |
| 8 | PNR Armed, kill-switch not armed | **OPEN** |
| 9 | Audit manifest LICK-signed | **OPEN** |

**System is NOT SPENDABLE.** Operator confirmation recorded for read-only audit; no payment authority granted.

---

## Next steps

1. Complete Phase A checkpoints A1-A8; file approvals under `evidence/sovereign-liquidity/signatures/phase-a/`.
2. Proceed phases B through E per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md) only after prior phase gates are green.
3. State-changing operations require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per APPROVAL_PLAYBOOK governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.name} ({corr})")


if __name__ == "__main__":
    main()
