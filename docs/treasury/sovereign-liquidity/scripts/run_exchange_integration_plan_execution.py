"""Read-only EXCHANGE_INTEGRATION_PLAN execution report generator (non-executable)."""

from __future__ import annotations

import json
import os
import re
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
) / "EXCHANGE_INTEGRATION_PLAN_EXECUTION.md"

SECTION_MARKERS = [
    "## 1. Purpose",
    "## 2. Strategic Objectives",
    "## 3. Venue Scope",
    "## 4. Execution Flow",
    "## 5. Tokenised Liquidity Concept",
    "## 6. Required Configuration",
    "## 7. Risk Controls",
    "## 8. Evidence and Audit",
    "## 9. Integration Dependencies",
    "## 10. Document Control",
]

ENVELOPE_EXPECTED = {
    "krakenMaxPct": 40,
    "bybitMaxPct": 35,
    "cexTotalMaxPct": 60,
}

ENVELOPE_PLAN_TOKENS = {
    "krakenMaxPct": ("KRAKEN_MAX_ALLOCATION_PCT", "40"),
    "bybitMaxPct": ("BYBIT_MAX_ALLOCATION_PCT", "35"),
    "cexTotalMaxPct": ("CEX_TOTAL_MAX_PCT", "60"),
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _has_literal_secret(text: str) -> bool:
    if re.search(r"api[_-]?secret\s*[:=]\s*['\"][^<'\"]{8,}", text, re.I):
        return True
    if re.search(r"0x[a-fA-F0-9]{40}", text):
        return True
    return False


def main() -> None:
    now = datetime.now(timezone.utc)
    corr = f"sl-exchange-plan-{now.strftime('%Y%m%d')}-exec-confirmed"

    plan_path = PACK / "EXCHANGE_INTEGRATION_PLAN.md"
    alignment_path = PACK / "DELEGATED_AUTHORITY_ALIGNMENT.md"
    envelope_path = EVIDENCE / "exchanges/exchange-envelope-v1.json"

    plan = _read(plan_path)
    alignment = _read(alignment_path) if alignment_path.exists() else ""

    section_checks = {m: m in plan for m in SECTION_MARKERS}
    venues_ok = "Kraken" in plan and "Bybit" in plan
    routing_ok = "EXCHANGE_ASSIST" in plan and "INTERNAL_ONLY" in plan
    fail_closed_ok = "fail-closed" in plan.lower() or "Fail-closed" in plan
    non_executable_ok = "non-executable" in plan.lower() or "conceptual" in plan.lower()
    no_secrets_ok = not _has_literal_secret(plan)
    alignment_ref_ok = (
        "DELEGATED_AUTHORITY_ALIGNMENT" in plan and alignment_path.exists()
    )

    envelope_data: dict = {}
    envelope_present = envelope_path.exists()
    envelope_parity: dict[str, bool] = {}
    if envelope_present:
        envelope_data = json.loads(_read(envelope_path))
        for key, expected in ENVELOPE_EXPECTED.items():
            envelope_parity[key] = envelope_data.get(key) == expected

    plan_pct_ok = True
    for key, (token, pct) in ENVELOPE_PLAN_TOKENS.items():
        if token not in plan or pct not in plan:
            plan_pct_ok = False

    scaffold_dirs = {
        "exchanges/routing": (EVIDENCE / "exchanges/routing").is_dir(),
        "exchanges/trades": (EVIDENCE / "exchanges/trades").is_dir(),
        "exchanges/withdrawals": (EVIDENCE / "exchanges/withdrawals").is_dir(),
        "kraken-allocation-snapshots": (
            EVIDENCE / "exchanges/kraken-allocation-snapshots"
        ).is_dir(),
        "bybit-allocation-snapshots": (
            EVIDENCE / "exchanges/bybit-allocation-snapshots"
        ).is_dir(),
    }

    referenced_artifacts = {
        "pool-risk-params-v1.json": (
            EVIDENCE / "pools/pool-risk-params-v1.json"
        ).exists(),
        "confirmation-policy-v1.json": (
            EVIDENCE / "bridges/confirmation-policy-v1.json"
        ).exists()
        or (EVIDENCE / "pools/confirmation-policy-v1.json").exists(),
    }

    envelope_ok = envelope_present and all(envelope_parity.values()) and plan_pct_ok
    structure_ok = all(section_checks.values())
    overall = (
        structure_ok
        and venues_ok
        and routing_ok
        and fail_closed_ok
        and non_executable_ok
        and no_secrets_ok
        and alignment_ref_ok
        and envelope_ok
    )
    spendable = False

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    section_rows = "\n".join(
        f"| {m.split('. ', 1)[1]} | {yn(ok)} |" for m, ok in section_checks.items()
    )
    envelope_rows = "\n".join(
        f"| `{key}` | {envelope_data.get(key, 'missing')} | {expected} | {yn(ok)} |"
        for key, expected in ENVELOPE_EXPECTED.items()
        for ok in [envelope_parity.get(key, False)]
    )
    scaffold_rows = "\n".join(
        f"| `{path}` | {'OPEN (scaffold)' if not ok else 'present'} |"
        for path, ok in scaffold_dirs.items()
    )
    artifact_rows = "\n".join(
        f"| `{name}` | {'OPEN (referenced)' if not ok else 'present'} |"
        for name, ok in referenced_artifacts.items()
    )

    report = f"""# Exchange Integration Plan Execution Report

**Document:** `EXCHANGE_INTEGRATION_PLAN.md`
**Execution class:** Read-only governance audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: EXCHANGE_INTEGRATION_PLAN` (read-only audit)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall scaffold result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **{"true" if spendable else "false"}**

---

## Document structure

| Section | Result |
| --- | --- |
{section_rows}

---

## Venue and routing design

| Check | Result |
| --- | --- |
| Kraken and Bybit scoped | {yn(venues_ok)} |
| Routing outputs (`INTERNAL_ONLY`, `EXCHANGE_ASSIST`) | {yn(routing_ok)} |
| Fail-closed routing stated | {yn(fail_closed_ok)} |
| Non-executable / conceptual posture | {yn(non_executable_ok)} |
| No literal secrets or live `0x` addresses | {yn(no_secrets_ok)} |
| Cross-reference to DELEGATED_AUTHORITY_ALIGNMENT | {yn(alignment_ref_ok)} |

---

## Exchange envelope parity

| Field | `exchange-envelope-v1.json` | Plan expectation | Match |
| --- | --- | --- | --- |
{envelope_rows}

| Check | Result |
| --- | --- |
| Envelope artifact present | {yn(envelope_present)} |
| Plan allocation tokens (40/35/60 pct) | {yn(plan_pct_ok)} |

---

## Evidence scaffold (runtime paths)

| Path under `evidence/sovereign-liquidity/` | Status |
| --- | --- |
{scaffold_rows}

---

## Referenced policy artifacts

| Artifact | Status |
| --- | --- |
{artifact_rows}

---

## Governance posture

**System is NOT SPENDABLE.** Operator confirmation recorded for read-only audit; no payment authority granted.

- Phase A5 (`exchange-envelope-v1.json`) and Phase C7 approvals remain **PENDING**.
- CEX routing adapters and live credentials are **not** armed.

---

## Open items

| Item | Owner | Status |
| --- | --- | --- |
| Populate routing/trades/withdrawals evidence folders | Operator | OPEN |
| `pool-risk-params-v1.json` scaffold | Commander | OPEN |
| `confirmation-policy-v1.json` scaffold | Operator | OPEN |
| Treasurer sign-off on envelope v1.0.0 | Treasurer | Pending |
| Wire `SLIPPAGE_*_BPS` alerts in production dashboard | Operator | Pending |

---

## Next steps

1. Complete Phase A5 per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md).
2. Keep envelope percentages aligned with [DELEGATED_AUTHORITY_ALIGNMENT.md](DELEGATED_AUTHORITY_ALIGNMENT.md).
3. State-changing operations require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per sovereign liquidity governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.name} ({corr})")


if __name__ == "__main__":
    main()
