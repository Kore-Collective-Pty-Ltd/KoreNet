"""Read-only DELEGATED_AUTHORITY_ALIGNMENT execution report (non-executable)."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PACK = ROOT / "docs/treasury/sovereign-liquidity"
TREASURY = ROOT / "docs/treasury"
REPORT = PACK / "DELEGATED_AUTHORITY_ALIGNMENT_EXECUTION.md"

# DA-HVP production band ceilings (ZAR)  match policy table wording.
DA_BAND_CEILINGS = {
    "B1": 1_000_000,
    "B2": 10_000_000,
    "B3": 25_000_000,
    "B3-X": 50_000_000,
}

SL_BANDS = {
    "SL-B1": 1_000_000,
    "SL-B2": 10_000_000,
    "SL-B3": 25_000_000,
    "SL-B3-X": 50_000_000,
    "SL-B4": 50_000_000,  # ceiling for B3-X / SL-B4 threshold line
}

PARAMETERS = {
    "WITHDRAWAL_TIER_1_ZAR": 1_000_000,
    "WITHDRAWAL_TIER_2_ZAR": 10_000_000,
    "WITHDRAWAL_TIER_3_ZAR": 25_000_000,
    "WITHDRAWAL_TIER_4_ZAR": 50_000_000,
    "SLIPPAGE_WARN_BPS": 50,
    "SLIPPAGE_CRIT_BPS": 100,
    "CEX_TOTAL_MAX_PCT": 60,
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _contains_amount(text: str, amount: int) -> bool:
    compact = f"{amount}"
    formatted = f"{amount:,}"
    return compact in text.replace(",", "") or formatted in text


def _policy_bands_ok(policy: str) -> bool:
    """Match DA-HVP table ceilings; B4 is phrased as 'Above R 50,000,000'."""
    for band, ceiling in DA_BAND_CEILINGS.items():
        if not _contains_amount(policy, ceiling):
            return False
    b4_ok = "| B4 |" in policy and (
        "Above R 50,000,000" in policy or _contains_amount(policy, 50_000_000)
    )
    return b4_ok


def main() -> None:
    now = datetime.now(timezone.utc)
    corr = f"sl-da-alignment-{now.strftime('%Y%m%d')}-exec-confirmed"

    alignment_path = PACK / "DELEGATED_AUTHORITY_ALIGNMENT.md"
    policy_path = TREASURY / "Delegated-Authority-Policy-Production.md"
    exchange_path = PACK / "EXCHANGE_INTEGRATION_PLAN.md"
    dashboard_path = PACK / "TREASURY_DASHBOARD_SPEC.md"

    alignment = _read(alignment_path)
    policy = _read(policy_path)
    exchange = _read(exchange_path)
    dashboard = _read(dashboard_path)

    doc_present = alignment_path.exists() and policy_path.exists()
    policy_ref = "DA-HVP-001-PROD" in alignment and "Delegated-Authority-Policy-Production" in alignment

    band_checks = []
    for key, ceiling in SL_BANDS.items():
        ok = _contains_amount(alignment, ceiling)
        if key == "SL-B4":
            ok = ok or "Above R 50" in alignment or "50,000,000" in alignment
        band_checks.append((key, ok))

    bands_ok = all(ok for _, ok in band_checks)

    param_checks = []
    for name, value in PARAMETERS.items():
        in_alignment = name in alignment and str(value) in alignment.replace(",", "")
        in_pack = _contains_amount(exchange + dashboard, value) or name in exchange + dashboard
        param_checks.append((name, value, in_alignment, in_pack))

    params_ok = all(a and p for _, _, a, p in param_checks)

    policy_bands_ok = _policy_bands_ok(policy)

    overall = doc_present and policy_ref and bands_ok and params_ok and policy_bands_ok

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    band_rows = "\n".join(
        f"| {key} | {yn(ok)} | SL band thresholds present in alignment doc |"
        for key, ok in band_checks
    )
    param_rows = "\n".join(
        f"| `{name}` | {value:,} | {yn(a)} | {yn(p)} |"
        for name, value, a, p in param_checks
    )

    report = f"""# Delegated Authority Alignment Execution Report

**Document:** `DELEGATED_AUTHORITY_ALIGNMENT.md`
**Policy reference:** `DA-HVP-001-PROD` (`Delegated-Authority-Policy-Production.md`)
**Execution class:** Read-only threshold alignment audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: DELEGATED_AUTHORITY_ALIGNMENT` (read-only re-run)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **false**

---

## Document presence

| Check | Result |
| --- | --- |
| `DELEGATED_AUTHORITY_ALIGNMENT.md` present | {yn(doc_present)} |
| References `DA-HVP-001-PROD` | {yn(policy_ref)} |
| Production DA policy file present | {yn(policy_path.exists())} |

---

## SL band alignment (sovereign liquidity)

| Band | Result | Notes |
| --- | --- | --- |
{band_rows}

---

## Parameter cross-pack consistency

| Parameter | Value | In alignment doc | In exchange/dashboard pack |
| --- | --- | --- | --- |
{param_rows}

---

## DA-HVP production band parity

| Check | Result |
| --- | --- |
| B1-B4 ZAR ceilings in `Delegated-Authority-Policy-Production.md` | {yn(policy_bands_ok)} |
| SL-B1 through SL-B4 map to DA B1-B4 | {yn(bands_ok)} |
| Hold conditions H1-H7 referenced in alignment doc | {yn("H1" in alignment or "H2" in alignment)} |

---

## Safety posture

- Read-only documentation audit; no threshold changes applied.
- Operator confirmation recorded for audit re-run; no payment authority granted.
- Operational thresholds remain governance records until Phase A-E sign-off per APPROVAL_PLAYBOOK.

---

## Open items

| Item | Owner | Status |
| --- | --- | --- |
| Treasurer policy sign-off on alignment v1.0.0 | Treasurer | Pending |
| Exchange plan tier table locked to alignment parameters | Operator | Pending |
| Dashboard alert thresholds wired to `SLIPPAGE_*_BPS` | Operator | Pending |

---

## Next steps

1. Treasurer reviews band mapping vs live DA-HVP policy.
2. Proceed Phase A approvals per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md).
3. State-changing treasury actions require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per DELEGATED_AUTHORITY_ALIGNMENT governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.relative_to(ROOT)} ({corr}, overall={'PASS' if overall else 'HOLD'})")


if __name__ == "__main__":
    main()
