"""Read-only AUDIT_EVIDENCE_PACK execution report generator (non-executable)."""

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
) / "AUDIT_EVIDENCE_PACK_EXECUTION.md"

SECTION_MARKERS = [
    "## 1. Purpose",
    "## 2. Evidence Principles",
    "## 3. Section A",
    "## 4. Section B",
    "## 5. Section C",
    "## 6. Section D",
    "## 7. Section E",
    "## 8. Section F",
    "## 9. Document Control",
]

EVIDENCE_SECTIONS = [
    "Section A",
    "Section B",
    "Section C",
    "Section D",
    "Section E",
    "Section F",
]

BRIDGE_STAGES = ["Quote", "Lock", "Swap", "Settle", "Release"]

EXPECTED_POOLS = [
    "POOL-ETH-BTC",
    "POOL-ETH-USDC",
    "POOL-ETH-USDT",
    "POOL-BTC-USDC",
    "POOL-BTC-USDT",
]

CORE_SCaffold = [
    "contracts/manifest-v1.json",
    "contracts/address-registry-v1.json",
    "pools/catalogue-v1.json",
    "pools/seed-authorisation-v1.json",
    "bridges/corridor-register-v1.json",
    "vaults/deployed-vs-reserved-v1.json",
    "exchanges/exchange-envelope-v1.json",
    "signatures/multisig-roster-v1.json",
    "audit_hashes/manifest-template.json",
]

DEFERRED_SCaffold = [
    "pools/pricing-assumptions-v1.json",
    "pools/risk-params-v1.json",
    "pools/treasury-ownership-v1.json",
    "contracts/source-hash-v1.json",
    "contracts/admin-binding-v1.json",
    "contracts/upgrade-posture-v1.json",
    "vaults/kbtc-governance-v1.json",
    "bridges/in-flight-register.json",
]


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
    corr = f"sl-audit-evidence-pack-{now.strftime('%Y%m%d')}-exec-confirmed"

    pack_path = PACK / "AUDIT_EVIDENCE_PACK.md"
    pack = _read(pack_path)

    section_checks = {m: m in pack for m in SECTION_MARKERS}
    section_doc_checks = {s: s in pack for s in EVIDENCE_SECTIONS}
    bridge_stage_checks = {s: s in pack for s in BRIDGE_STAGES}
    pool_doc_checks = {p: p in pack for p in EXPECTED_POOLS}

    principles_ok = (
        ("SHA-256" in pack or "sha256" in pack.lower())
        and "correlationId" in pack
        and "LICK" in pack
    )
    read_only_ok = "read-only" in pack.lower() or "non-executable" in pack.lower()
    no_secrets_ok = not _has_literal_secret(pack)
    checklist_ok = "Evidence completeness checklist" in pack

    scaffold_checks = {rel: (EVIDENCE / rel).exists() for rel in CORE_SCaffold}
    deferred_checks = {rel: (EVIDENCE / rel).exists() for rel in DEFERRED_SCaffold}

    phase_dirs = {
        f"phase-{c}": (EVIDENCE / "signatures" / f"phase-{c}").is_dir() for c in "abcde"
    }

    approved = pending = 0
    for j in EVIDENCE.rglob("*-approval.json"):
        data = json.loads(_read(j))
        if data.get("status") == "APPROVED":
            approved += 1
        else:
            pending += 1

    catalogue_pools: list[str] = []
    pool_catalogue_ok = False
    catalogue_path = EVIDENCE / "pools/catalogue-v1.json"
    if catalogue_path.exists():
        catalogue_pools = json.loads(_read(catalogue_path)).get("pools", [])
        pool_catalogue_ok = set(EXPECTED_POOLS) == set(catalogue_pools)

    manifest_template_ok = False
    manifest_path = EVIDENCE / "audit_hashes/manifest-template.json"
    if manifest_path.exists():
        manifest = json.loads(_read(manifest_path))
        manifest_template_ok = (
            manifest.get("manifestId") is not None
            and isinstance(manifest.get("files"), list)
            and len(manifest.get("files", [])) > 0
        )

    structure_ok = all(section_checks.values()) and all(section_doc_checks.values())
    bridge_ok = all(bridge_stage_checks.values())
    pools_ok = all(pool_doc_checks.values()) and pool_catalogue_ok
    scaffold_ok = all(scaffold_checks.values()) and all(phase_dirs.values())
    overall = (
        structure_ok
        and bridge_ok
        and pools_ok
        and scaffold_ok
        and principles_ok
        and read_only_ok
        and no_secrets_ok
        and checklist_ok
        and manifest_template_ok
    )
    spendable = False

    def yn(ok: bool) -> str:
        return "PASS" if ok else "FAIL"

    section_rows = "\n".join(
        f"| {m.split('. ', 1)[1]} | {yn(ok)} |" for m, ok in section_checks.items()
    )
    evidence_section_rows = "\n".join(
        f"| {s} | {yn(ok)} |" for s, ok in section_doc_checks.items()
    )
    bridge_rows = "\n".join(
        f"| {stage} | {yn(ok)} |" for stage, ok in bridge_stage_checks.items()
    )
    scaffold_rows = "\n".join(
        f"| `{path}` | {yn(ok)} |" for path, ok in scaffold_checks.items()
    )
    deferred_rows = "\n".join(
        f"| `{path}` | {'present' if ok else 'OPEN (deferred)'} |"
        for path, ok in deferred_checks.items()
    )
    phase_rows = "\n".join(
        f"| `signatures/phase-{c}` | {yn(ok)} |" for c, ok in phase_dirs.items()
    )
    pool_rows = "\n".join(
        f"| `{pid}` | {yn(ok)} |" for pid, ok in pool_doc_checks.items()
    )

    report = f"""# Audit Evidence Pack Execution Report

**Document:** `AUDIT_EVIDENCE_PACK.md`
**Execution class:** Read-only governance audit (no funds movement)
**Correlation ID:** `{corr}`
**Operator confirmation:** `CONFIRM RUNBOOK EXECUTION: AUDIT_EVIDENCE_PACK` (read-only audit)
**Executed at:** {now.strftime("%Y-%m-%dT%H:%M:%SZ")} (UTC)
**Overall scaffold result:** **{"PASS" if overall else "HOLD"}**
**SPENDABLE state:** **{"true" if spendable else "false"}**

---

## Document structure

| Section | Result |
| --- | --- |
{section_rows}

---

## Evidence sections (A-F)

| Section | Documented |
| --- | --- |
{evidence_section_rows}

| Principle | Result |
| --- | --- |
| Hash anchoring (SHA-256 manifest) | {yn("SHA-256" in pack or "sha256" in pack.lower())} |
| `correlationId` discipline | {yn("correlationId" in pack)} |
| LICK attestation referenced | {yn("LICK" in pack)} |
| Completeness checklist (section 8.3) | {yn(checklist_ok)} |
| Read-only / non-executable posture | {yn(read_only_ok)} |
| No literal secrets or live `0x` addresses | {yn(no_secrets_ok)} |

---

## Bridge lifecycle (5-stage bundle)

| Stage | Documented |
| --- | --- |
{bridge_rows}

---

## Pool registry parity

| Pool ID | In pack |
| --- | --- |
{pool_rows}

| Catalogue parity | {yn(pool_catalogue_ok)} |
| Catalogue pools | `{", ".join(catalogue_pools) if catalogue_pools else "missing"}` |

---

## Core evidence scaffold

| Artifact | Present |
| --- | --- |
{scaffold_rows}

---

## Phase signature folders

| Folder | Present |
| --- | --- |
{phase_rows}

---

## Approval record status

| Metric | Value |
| --- | --- |
| Total checkpoint JSON stubs | {approved + pending} |
| APPROVED | {approved} |
| PENDING | {pending} |
| Audit manifest template valid | {yn(manifest_template_ok)} |

---

## Deferred scaffold (post-Phase B population)

| Artifact | Status |
| --- | --- |
{deferred_rows}

---

## Governance posture

**System is NOT SPENDABLE.** Operator confirmation recorded for read-only audit; no payment authority granted.

- Phase A6 (audit pack acceptance) remains **PENDING**.
- Production LICK-signed manifest and completeness checklist items 1-8 are **OPEN**.

---

## Open items

| Item | Owner | Status |
| --- | --- | --- |
| Populate pricing / risk-params / KBTC governance artifacts | Treasurer | OPEN |
| Contract verification and deployment records | Engineering | OPEN |
| Bridge ops bundles under `bridges/ops/` | Operator | OPEN |
| Daily deployed-vs-reserved dated snapshots | Treasurer | OPEN |
| LICK-signed production manifest | Scribe | OPEN |

---

## Next steps

1. Complete Phase A6 per [APPROVAL_PLAYBOOK.md](APPROVAL_PLAYBOOK.md).
2. Populate deferred artifacts per section 8.1 as phases B-E advance.
3. State-changing operations require `CONFIRM RUNBOOK EXECUTION: <runbookId>`.

---

*Generated by read-only execution per sovereign liquidity governance pack*
"""
    REPORT.write_text(report, encoding="utf-8")
    print(f"Wrote {REPORT.name} ({corr})")


if __name__ == "__main__":
    main()
