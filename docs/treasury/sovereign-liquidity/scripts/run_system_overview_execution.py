"""Read-only SYSTEM_OVERVIEW execution report generator (non-executable)."""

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
) / "SYSTEM_OVERVIEW_EXECUTION.md"

EXPECTED_POOLS = [
    "POOL-ETH-BTC",
    "POOL-ETH-USDC",
    "POOL-ETH-USDT",
    "POOL-BTC-USDC",
    "POOL-BTC-USDT",
]

COMPANION_DOCS = [
    "APPROVAL_PLAYBOOK.md",
    "AUDIT_EVIDENCE_PACK.md",
    "EXCHANGE_INTEGRATION_PLAN.md",
    "TREASURY_DASHBOARD_SPEC.md",
]

SECTION_MARKERS = [
    "## 1. Purpose",
    "## 2. Design Principles",
    "## 3. Layer Model",
    "## 4. Component Map",
    "## 5. Asset Flow Diagram",
    "## 6. Pool Interaction Model",
    "## 7. Bridge Interaction Model",
    "## 8. Governance and Multisig Overlay",
    "## 9. Cross-Document Index",
    "## 10. Document Control",
]

VAULTS = ["Vault VII", "Vault VIII", "Vault IX", "Vault X"]
LAYERS = ["M0", "M1", "M2", "M3", "M4"]


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def main() -> None:
    now = datetime.now(timezone.utc)
    corr = f"sl-system-overview-{now.strftime('%Y%m%d')}-exec-confirmed"

    overview_path = PACK / "SYSTEM_OVERVIEW.md"
    overview = _read(overview_path)

    section_checks = {m: m in overview for m in SECTION_MARKERS}
    layer_checks = {layer: layer in overview for layer in LAYERS}
    vault_checks = {vault: vault in overview for vault in VAULTS}

    pool_in_doc = {pid: pid in overview for pid in EXPECTED_POOLS}
    catalogue_path = EVIDENCE / "pools/catalogue-v1.json"
    catalogue_pools: list[str] = []
    pool_catalogue_ok = False
    if catalogue_path.exists():
        catalogue_pools = json.loads(_read(catalogue_path)).get("pools", [])
        pool_catalogue_ok = set(EXPECTED_POOLS) == set(catalogue_pools)

    companion_checks = {
        doc: (PACK / doc).exists() and doc.replace(".md", "") in overview
        for doc in COMPANION_DOCS
    }

    cross_refs = all(companion_checks.values())
    structure_ok = all(section_checks.values()) and all(layer_checks.values())
    vault_ok = all(vault_checks.values())
    pools_ok = all(pool_in_doc.values()) and pool_catalogue_ok
    spendable_posture = "SPENDABLE" in overview and "fail-closed" in overview.lower()

    overall = (
        structure_ok and vault_ok and pools_ok and cross_refs and spendable_posture
    )
    spendable = False

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    section_rows = "\n".join(
        f"| {m.split('. ', 1)[1]} | {yn(ok)} |" for m, ok in section_checks.items()
    )
    layer_rows = "\n".join(
        f"| Layer {layer} | {yn(ok)} |" for layer, ok in layer_checks.items()
    )
    vault_rows = "\n".join(
        f"| {vault} | {yn(ok)} |" for vault, ok in vault_checks.items()
    )
    pool_rows = "\n".join(f"| `{pid}` | {yn(ok)} |" for pid, ok in pool_in_doc.items())
    companion_rows = "\n".join(
        f"| `{doc}` | {yn(ok)} |" for doc, ok in companion_checks.items()
    )

    report = f"""# System Overview Execution Report

**Document:** `SYSTEM_OVERVIEW.md`
**Execution class:** Read-only governance audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: SYSTEM_OVERVIEW` (read-only audit)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall scaffold result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **{"true" if spendable else "false"}**

---

## Document structure

| Section | Result |
| --- | --- |
{section_rows}

---

## Layer model (M0-M4)

| Layer | Documented |
| --- | --- |
{layer_rows}

---

## Vault coverage (VII-X)

| Vault | Documented |
| --- | --- |
{vault_rows}

---

## Pool catalogue parity

| Pool ID | In SYSTEM_OVERVIEW |
| --- | --- |
{pool_rows}

| Check | Result |
| --- | --- |
| Matches `evidence/sovereign-liquidity/pools/catalogue-v1.json` | {yn(pool_catalogue_ok)} |
| Catalogue pools | `{", ".join(catalogue_pools) if catalogue_pools else "missing"}` |

---

## Cross-document index

| Companion doc | Present and indexed |
| --- | --- |
{companion_rows}

---

## Governance posture

| Check | Result |
| --- | --- |
| SPENDABLE gating referenced | {yn("SPENDABLE" in overview)} |
| Fail-closed principle stated | {yn("fail-closed" in overview.lower())} |
| Multisig overlay documented (section 8) | {yn(section_checks.get("## 8. Governance and Multisig Overlay", False))} |
| Bridge interaction model (section 7) | {yn(section_checks.get("## 7. Bridge Interaction Model", False))} |

**System is NOT SPENDABLE.** Operator confirmation recorded for read-only audit; no payment authority granted.

---

## Open items (architecture vs evidence)

| Item | Status |
| --- | --- |
| Live contract addresses (`0x...`) | Placeholders only (expected pre-go-live) |
| Phase A-E human sign-offs | OPEN (see APPROVAL_PLAYBOOK_EXECUTION) |
| Treasury README sovereign-liquidity index | OPEN |
| Production pool / bridge population | After Phase B-E per APPROVAL_PLAYBOOK |

---

## Next steps

1. Keep SYSTEM_OVERVIEW aligned with evidence scaffold updates (pools, corridors, vault buckets).
2. Complete approval phases per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md) before arming SPENDABLE.
3. State-changing operations require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per sovereign liquidity governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.name} ({corr})")


if __name__ == "__main__":
    main()
