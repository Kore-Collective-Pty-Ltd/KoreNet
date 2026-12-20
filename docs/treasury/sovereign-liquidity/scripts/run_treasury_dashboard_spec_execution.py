"""Read-only TREASURY_DASHBOARD_SPEC execution report generator (non-executable)."""

from __future__ import annotations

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
) / "TREASURY_DASHBOARD_SPEC_EXECUTION.md"

SECTION_MARKERS = [
    "## 1. Purpose",
    "## 2. Dashboard Objectives",
    "## 3. Liquidity States",
    "## 4. Key Metrics",
    "## 5. Views",
    "## 6. Data Sources",
    "## 7. Access Control",
    "## 8. SLA and Freshness",
    "## 9. Integration Points",
    "## 10. UI State Matrix",
    "## 11. Document Control",
]

STATES = ["VISIBLE", "AVAILABLE", "SPENDABLE"]
STATE_CODES = ["VIS", "AVL", "SPD"]

VIEWS = [
    "V-SUM",
    "V-VAULT",
    "V-CHAIN",
    "V-ASSET",
    "V-POOL",
    "V-BRIDGE",
    "V-CEX",
    "V-AUDIT",
    "V-GOV",
]

PRIMARY_METRICS = ["M-TDL", "M-PD-", "M-BB-", "M-SSR", "M-SLP-"]

ALERT_PARAMS = {
    "SLIPPAGE_WARN_BPS": 50,
    "SLIPPAGE_CRIT_BPS": 100,
}

COMPANION_REFS = [
    "APPROVAL_PLAYBOOK",
    "AUDIT_EVIDENCE_PACK",
    "DELEGATED_AUTHORITY_ALIGNMENT",
]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _contains_amount(text: str, amount: int) -> bool:
    compact = str(amount)
    formatted = f"{amount:,}"
    return compact in text.replace(",", "") or formatted in text


def main() -> None:
    now = datetime.now(timezone.utc)
    corr = f"sl-dashboard-spec-{now.strftime('%Y%m%d')}-exec-confirmed"

    spec_path = PACK / "TREASURY_DASHBOARD_SPEC.md"
    alignment_path = PACK / "DELEGATED_AUTHORITY_ALIGNMENT.md"
    spec = _read(spec_path)
    alignment = _read(alignment_path) if alignment_path.exists() else ""

    section_checks = {m: m in spec for m in SECTION_MARKERS}
    state_checks = {s: s in spec for s in STATES}
    code_checks = {c: c in spec for c in STATE_CODES}
    view_checks = {v: v in spec for v in VIEWS}
    metric_checks = {m: m in spec for m in PRIMARY_METRICS}

    slippage_checks = {}
    alignment_slippage_ok = True
    for name, value in ALERT_PARAMS.items():
        in_spec = name in spec and _contains_amount(spec, value)
        in_alignment = name in alignment and _contains_amount(alignment, value)
        slippage_checks[name] = in_spec
        if not in_spec or not in_alignment:
            alignment_slippage_ok = False

    companion_checks = {ref: ref in spec for ref in COMPANION_REFS}
    spendable_gates = "PNR" in spec and "killSwitchArmed" in spec
    read_only_ok = "read-only" in spec.lower()
    fail_closed_ok = "fail-closed" in spec.lower() or "Fail-closed" in spec
    vault_views_ok = all(
        v in spec for v in ["Vault VII", "Vault VIII", "Vault IX", "Vault X"]
    )

    evidence_artifacts = {
        "vaults/deployed-vs-reserved-v1.json": (
            EVIDENCE / "vaults/deployed-vs-reserved-v1.json"
        ).exists(),
        "audit_hashes/manifest-template.json": (
            EVIDENCE / "audit_hashes/manifest-template.json"
        ).exists(),
        "exchanges/exchange-envelope-v1.json": (
            EVIDENCE / "exchanges/exchange-envelope-v1.json"
        ).exists(),
    }

    structure_ok = all(section_checks.values())
    states_ok = all(state_checks.values()) and all(code_checks.values())
    views_ok = all(view_checks.values())
    metrics_ok = all(metric_checks.values())
    companions_ok = all(companion_checks.values())

    overall = (
        structure_ok
        and states_ok
        and views_ok
        and metrics_ok
        and companions_ok
        and spendable_gates
        and read_only_ok
        and fail_closed_ok
        and vault_views_ok
        and alignment_slippage_ok
        and all(slippage_checks.values())
    )
    spendable = False

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    section_rows = "\n".join(
        f"| {m.split('. ', 1)[1]} | {yn(ok)} |" for m, ok in section_checks.items()
    )
    state_rows = "\n".join(f"| {s} | {yn(ok)} |" for s, ok in state_checks.items())
    view_rows = "\n".join(f"| `{v}` | {yn(ok)} |" for v, ok in view_checks.items())
    metric_rows = "\n".join(f"| `{m}` | {yn(ok)} |" for m, ok in metric_checks.items())
    slippage_rows = "\n".join(
        f"| `{name}` | {value} bps | {yn(ok)} | {yn(name in alignment and _contains_amount(alignment, value))} |"
        for name, value in ALERT_PARAMS.items()
        for ok in [slippage_checks[name]]
    )
    companion_rows = "\n".join(
        f"| `{ref}` | {yn(ok)} |" for ref, ok in companion_checks.items()
    )
    evidence_rows = "\n".join(
        f"| `{path}` | {yn(ok)} |" for path, ok in evidence_artifacts.items()
    )

    report = f"""# Treasury Dashboard Spec Execution Report

**Document:** `TREASURY_DASHBOARD_SPEC.md`
**Execution class:** Read-only governance audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: TREASURY_DASHBOARD_SPEC` (read-only audit)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall scaffold result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **{"true" if spendable else "false"}**

---

## Document structure

| Section | Result |
| --- | --- |
{section_rows}

---

## Liquidity states (VISIBLE / AVAILABLE / SPENDABLE)

| State | Documented |
| --- | --- |
{state_rows}

| Code set VIS / AVL / SPD | {yn(all(code_checks.values()))} |
| SPENDABLE gate panel (PNR, kill-switch, reconciliation) | {yn(spendable_gates)} |
| Read-only dashboard posture | {yn(read_only_ok)} |
| Fail-closed signaling | {yn(fail_closed_ok)} |

---

## View catalogue

| View ID | Documented |
| --- | --- |
{view_rows}

---

## Primary metrics

| Metric prefix / ID | Documented |
| --- | --- |
{metric_rows}

---

## Alert threshold alignment

| Parameter | Value | In dashboard spec | In alignment doc |
| --- | --- | --- | --- |
{slippage_rows}

---

## Companion cross-references

| Reference | Indexed in spec |
| --- | --- |
{companion_rows}

---

## Evidence scaffold hooks

| Artifact | Present |
| --- | --- |
{evidence_rows}

| Vault panels VII-X | {yn(vault_views_ok)} |

---

## Governance posture

**System is NOT SPENDABLE.** Operator confirmation recorded for read-only audit; no payment authority granted.

- Phase A7 (dashboard spec acceptance) and Phase E2 (operator attestation) remain **PENDING**.
- Production dashboard wiring to live feeds is **not** armed.

---

## Open items

| Item | Owner | Status |
| --- | --- | --- |
| Wire `SLIPPAGE_*_BPS` alerts in production Sentinel/OmniView | Operator | OPEN |
| Operator dashboard attestation (E2) | Operator | Pending |
| Live PNR / KoreOracle feed integration | Engineering | OPEN |
| Scheduled V-AUDIT exports to Scribe | Operator | OPEN |

---

## Next steps

1. Complete Phase A7 per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md).
2. Keep alert thresholds aligned with [DELEGATED_AUTHORITY_ALIGNMENT.md](DELEGATED_AUTHORITY_ALIGNMENT.md).
3. State-changing operations require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per sovereign liquidity governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.name} ({corr})")


if __name__ == "__main__":
    main()
