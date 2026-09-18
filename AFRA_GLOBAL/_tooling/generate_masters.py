#!/usr/bin/env python3
"""Generate the AFRA Global master registers (Phase 14).

Derives everything from the domain table in generate_structure.py plus the actual
state of the tree on disk. Nothing is hand-maintained, so a register can never
claim a document exists when it does not.

Usage:
    python AFRA_GLOBAL/_tooling/generate_masters.py [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_structure import (  # noqa: E402
    DOMAINS, BY_NUM, PALETTE, ROOT, VERSION, GENERATED, Domain, draft_presence,
)

GOV = ROOT / "00_Programme_Governance"
GEN_FILES = {
    "README.md", "SCOPE.md", "ROADMAP.md", "OWNERSHIP.md", "DEPENDENCIES.md",
    "STATUS.md", "QUALITY_STANDARD.md", "INDEX.md", "DOCUMENT_MAP.md",
    "GENERATION_LOG.md", "DEPENDENCY_GRAPH.md",
}


def authored(d: Domain) -> list[str]:
    """Deliverables that actually exist on disk."""
    return [x for x in d.deliverables if (ROOT / d.dirname / x).is_file()]


def words(p: Path) -> int:
    try:
        return len(p.read_text(encoding="utf-8").split())
    except OSError:
        return 0


def hdr(title: str, doc_id: str, purpose: str, owner: str = "Programme Owner") -> str:
    return (
        f"# {title}\n\n"
        f"| Field | Value |\n|---|---|\n"
        f"| **Title** | {title} |\n"
        f"| **Document ID** | {doc_id} |\n"
        f"| **Version** | {VERSION} |\n"
        f"| **Status** | GENERATED — reflects the tree at generation time |\n"
        f"| **Purpose** | {purpose} |\n"
        f"| **Scope** | All 36 programme directories |\n"
        f"| **Inherits** | [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) |\n"
        f"| **Owner** | {owner} |\n"
        f"| **Generated** | {GENERATED} |\n"
        f"| **Generator** | `_tooling/generate_masters.py` |\n\n"
        "> Generated from the domain table and the state of the tree on disk.\n"
        "> Hand-edits are overwritten. To change it, change the source and re-run.\n"
    )


FOOT = """
## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| {v} | {d} | Benjii Prime (generated) | Regenerated from tree state |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) | Superior instrument |
| [MASTER_INDEX.md](MASTER_INDEX.md) | Directory index |
| [MASTER_DOCUMENT_REGISTER.md](MASTER_DOCUMENT_REGISTER.md) | Document-level register |
""".format(v=VERSION, d=GENERATED)


# --------------------------------------------------------------------------

def m_index() -> str:
    rows = []
    for d in DOMAINS:
        a, t = len(authored(d)), len(d.deliverables)
        state = draft_presence(a, t)
        rows.append(
            f"| [`{d.dirname}`](../{d.dirname}/README.md) | {d.title} | {d.owner} | {state} |"
        )
    total_a = sum(len(authored(d)) for d in DOMAINS)
    total_d = sum(len(d.deliverables) for d in DOMAINS)
    return f"""{hdr("Master Index", "AFRA-00-MASTER-INDEX",
                    "Single index of every programme directory and its state.")}
---

## Programme directories

| Directory | Title | Owner | Deliverables |
|---|---|---|---|
{chr(10).join(rows)}

## Totals

| Metric | Value |
|---|---|
| Directories | {len(DOMAINS)} |
| Declared deliverables | {total_d} |
| Declared files present | {total_a} |
| Missing declared files | {total_d - total_a} |
| Generated governance files | {len(DOMAINS) * len(GEN_FILES)} |

## How to read this

`Deliverables` counts declared files that **exist on disk**, including declared
generated masters. `All drafts present` is a file-presence label, not a content,
approval or operational-completion verdict. Content checks are reported separately
by `_tooling/validate.py`; review and approval evidence are held per-document.

Per Charter Article 3.5 the programme is currently **designed**, not recognised,
funded, insured, audited or operational.
{FOOT}"""


def m_document_register() -> str:
    rows = []
    for d in DOMAINS:
        for x in d.deliverables:
            p = ROOT / d.dirname / x
            if p.is_file():
                status = "Generated file present" if x in BUILDERS else "Draft file present"
                rows.append(
                    f"| `{d.num}` | [{x}](../{d.dirname}/{x}) | {status} | "
                    f"{words(p):,} | {d.owner} | {d.assurance} |"
                )
            else:
                rows.append(
                    f"| `{d.num}` | `{x}` | File absent | — | {d.owner} | {d.assurance} |"
                )
    return f"""{hdr("Master Document Register", "AFRA-00-MASTER-DOCUMENT-REGISTER",
                    "Authoritative register of every declared programme document.",
                    "Company Secretary")}
---

## Register

| Dir | Document | Status | Words | Owner | Assurance |
|---|---|---|---|---|---|
{chr(10).join(rows)}

## Register rules

1. Every declared deliverable appears here whether or not it exists yet.
2. `Status` is derived from disk, not asserted. It cannot claim a document that
    is absent. Presence is not content validation, review, approval or completion;
    declared generated masters are included in the file count.
3. Superseded documents remain registered and are marked SUPERSEDED, never
   removed (Charter DOC-05).
4. This register aggregates each directory's `INDEX.md`.

## Evidence classification

No document in this register carries a programme-level `VERIFIED` classification.
Charter gaps E1–E6 remain open, so no document may assert recognition, funding,
insurance or audit.
{FOOT}"""


def m_roadmap() -> str:
    blocks = []
    for d in DOMAINS:
        rows = chr(10).join(
            f"| {h} | {m} |" for h, m in d.milestones
        )
        blocks.append(
            f"### `{d.num}` {d.title}\n\n| Horizon | Milestone |\n|---|---|\n{rows}\n"
        )
    return f"""{hdr("Master Roadmap", "AFRA-00-MASTER-ROADMAP",
                    "Consolidated view of every directory's horizons and gates.",
                    "Programme Director")}
---

## Gating principle

Horizons are **gated, not dated**. A horizon completes when its criteria are
evidenced, not when a date passes. Dates are added once funding and eligibility
are secured — committing earlier produces the plan-versus-actual divergence
Charter REP-07 forbids.

## Programme-wide blockers

| ID | Blocker | Blocks |
|---|---|---|
| E1 | No UAK constituting instrument | Institutional claims |
| E2 | No Kingdom of the Philippine Islands instrument | Jurisdictional claims |
| E3 | No NOMFC registration certificate | Entity capacity |
| E4 | Third-party coverage unverified | All `VERIFIED` financial claims |
| E5 | No audited financial statements | Any "audited" assertion |
| E6 | No licensed population or economic dataset | `18_Atlas`, `08_Financial_Models` |

E6 is the binding constraint on quantitative work. Until a dataset is licensed
and ingested, atlas indicators and financial models cannot be populated —
Charter Article 3.1 forbids filling them from recall.

## Horizons by directory

{chr(10).join(blocks)}
{FOOT}"""


def m_cross_reference() -> str:
    rows = []
    for d in DOMAINS:
        up = ", ".join(f"`{n}`" for n in d.upstream if n in BY_NUM) or "—"
        down = "all" if d.downstream == ["all"] else (
            ", ".join(f"`{n}`" for n in d.downstream if n in BY_NUM) or "—"
        )
        rows.append(
            f"| `{d.num}` | {d.title} | {up} | {down} | {', '.join(d.articles)} |"
        )
    return f"""{hdr("Master Cross Reference", "AFRA-00-MASTER-CROSS-REFERENCE",
                    "Every directory's dependencies and inherited Charter articles.")}
---

## Cross reference

| Dir | Title | Upstream | Downstream | Charter articles |
|---|---|---|---|---|
{chr(10).join(rows)}

## Charter article coverage

| Article | Subject | Inherited by |
|---|---|---|
{chr(10).join(
    f"| {a} | — | {', '.join('`' + d.num + '`' for d in DOMAINS if a in d.articles)} |"
    for a in sorted({a for d in DOMAINS for a in d.articles}, key=lambda s: (len(s), s))
)}

## Acyclicity

The dependency graph is acyclic by construction. The Charter has no upstream
dependency; every directory reaches it. A change creating a cycle indicates a
misplaced dependency — resolve by extracting the shared definition upstream.
{FOOT}"""


def m_governance_map() -> str:
    owners: dict[str, list[str]] = {}
    for d in DOMAINS:
        owners.setdefault(d.owner, []).append(d.num)
    assurers: dict[str, list[str]] = {}
    for d in DOMAINS:
        assurers.setdefault(d.assurance, []).append(d.num)
    return f"""{hdr("Master Governance Map", "AFRA-00-MASTER-GOVERNANCE-MAP",
                    "Who owns and assures what, across the whole programme.")}
---

## Structure

```mermaid
flowchart TD
    O["Programme Owner<br/>kill switch"]:::owner --> E[Executive]
    O --> D[Development]
    O --> A[Audit]
    O --> J[Judicial]
    A -.->|cannot be directed by| E
    A -.->|cannot be directed by| D
    classDef owner fill:{PALETTE['forest']},color:{PALETTE['white']},stroke:{PALETTE['gold']}
```

## Ownership

| Owner | Directories |
|---|---|
{chr(10).join(f"| {k} | {', '.join('`' + n + '`' for n in v)} |"
              for k, v in sorted(owners.items()))}

## Assurance

| Assurance | Directories |
|---|---|
{chr(10).join(f"| {k} | {', '.join('`' + n + '`' for n in v)} |"
              for k, v in sorted(assurers.items()))}

## Separation check

Charter Article 2.5 requires that proposer, approver and executor are distinct.
Any directory whose owner and assurance are the same role is a **defect**:

{chr(10).join(
    f"- **DEFECT** `{d.num}` {d.title} — owner and assurance are both {d.owner}"
    for d in DOMAINS if d.owner == d.assurance
) or "- None. Every directory has distinct owner and assurance."}

## Gate

No directory, owner or agent may execute an irreversible or financial action
without the exact phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>` **and** a
passing PNR preflight. The Owner's kill switch is supreme and fail-closed.
{FOOT}"""


def m_financial_map() -> str:
    fin = [d for d in DOMAINS if any(
        a.startswith(("4", "8")) for a in d.articles)]
    return f"""{hdr("Master Financial Map", "AFRA-00-MASTER-FINANCIAL-MAP",
                    "Where money is described, modelled and controlled.",
                    "Finance Director")}
---

## Directories bound by financial articles

| Dir | Title | Articles | Owner |
|---|---|---|---|
{chr(10).join(f"| [`{d.num}`](../{d.dirname}/README.md) | {d.title} | "
              f"{', '.join(a for a in d.articles if a.startswith(('4', '8')))} | {d.owner} |"
              for d in fin)}

## Parameter registers

All defined in Charter Article 4. Current state:

| Register | Prefix | Status |
|---|---|---|
| Funding | `FUND-*` | All `UNSET` |
| Investment | `INV-*` | All `UNSET` |
| Inflation | `INFL-*` | All `UNSET` |
| Population | `POP-*` | All `UNSET` |

**Consequence.** No financial model may be run. Charter Article 4.2 forbids
modelling on an invented return, and `INV-01` is `UNSET`.

## Entrenched financial rules

| Rule | Effect |
|---|---|
| `CAP-01` | Corpus is permanent and is not spent |
| `CAP-03` | Corpus may not be pledged, lent or rehypothecated |
| `CAP-04` | Corpus may not be borrowed against to fund distributions |
| `UBI-01` | Distributions paid only from yield |
| `UBI-02` | Insufficient yield reduces or pauses payment — never funded from capital |

`UBI-02` is the integrity clause. Funding distributions from capital or from later
contributions while presenting them as returns is the defining mechanic of a Ponzi
scheme, and the structure forbids it.

## Money movement

No document in any directory authorises money movement. Financial execution runs
through the gate under Charter Article 2.5 and `AGENTS.md`. No vote, ruling,
committee resolution or agent action substitutes for it.
{FOOT}"""


def m_atlas_map() -> str:
    atlas = [d for d in DOMAINS if "9.1" in d.articles or d.num in {"18", "19", "34"}]
    return f"""{hdr("Master Atlas Map", "AFRA-00-MASTER-ATLAS-MAP",
                    "Geographic and statistical coverage, and its honest limits.",
                    "Data Director")}
---

## Directories

| Dir | Title | Role |
|---|---|---|
{chr(10).join(f"| [`{d.num}`](../{d.dirname}/README.md) | {d.title} | {d.mission.split('.')[0]}. |"
              for d in atlas)}

## Atlas deliverables

| Atlas | Status |
|---|---|
{chr(10).join(
    f"| `{x}` | {'Draft file present' if (ROOT / '18_Atlas' / x).is_file() else 'File absent'} |"
    for x in BY_NUM['18'].deliverables
)}

## Binding data constraint

Gap **E6** is open: no population, economic or development dataset has been
licensed and ingested.

Until it closes, atlas indicators **cannot be populated**. Charter ATL-02 requires
every figure to cite publisher, series and vintage; Article 3.1 forbids supplying
figures from recall. Structure, standards and the source-licence register can be
built now — the numbers cannot.

## Standards

| ID | Standard |
|---|---|
| ATL-02 | Every figure cites publisher, series identifier and vintage |
| ATL-03 | One declared authoritative boundary source, named on every map |
| ATL-04 | Disputed boundaries shown as disputed; no position taken |
| ATL-06 | WGS 84 (EPSG:4326) unless a national grid is declared |
| ATL-07 | No interpolation across countries without a labelled method |
| ATL-08 | Missing data shown as missing, never rendered as zero |
| ATL-09 | No map implies programme jurisdiction over territory |

ATL-04 and ATL-08 are the two that matter most. Silently resolving a disputed
border makes a political claim the programme has no standing to make; rendering
missing data as zero produces confident, false maps.
{FOOT}"""


def m_brand_map() -> str:
    pal = chr(10).join(
        f"| `--{k}` | `{v}` | <!-- {v} --> |" for k, v in PALETTE.items()
    )
    return f"""{hdr("Master Brand Map", "AFRA-00-MASTER-BRAND-MAP",
                    "The KoreNation-led identity system and where it applies.",
                    "Brand Director")}
---

## Palette — KoreNation

Sourced from the live AFRA surface (`AFRA.Module/wwwroot/css/site.css`), not
invented. This is the programme's system per Owner instruction.

| Token | Hex | Swatch |
|---|---|---|
{pal}

## Brand guides

| Guide | Status |
|---|---|
{chr(10).join(
    f"| `{x}` | {'Draft file present' if (ROOT / '20_Brand' / x).is_file() else 'File absent'} |"
    for x in BY_NUM['20'].deliverables
)}

## Directories applying the brand

| Dir | Title |
|---|---|
{chr(10).join(f"| [`{d.num}`](../{d.dirname}/README.md) | {d.title} |"
              for d in DOMAINS if "20" in d.upstream)}

## Binding rules

| ID | Rule |
|---|---|
| BR-02 | Marks are not combined, recoloured, rotated or reconstructed |
| BR-03 | Institutional marks used only within Charter Article 2.4 limits |
| BR-04 | No third-party mark without written permission |
| BR-05 | Contrast meets WCAG 2.2 AA minimum |
| BR-06 | Brand never implies endorsement or recognition that does not exist |

BR-04 is a legal exposure, not a style preference. Placing a bank's, regulator's
or government's logo on programme material without permission is trademark
infringement and, where it implies a relationship, misrepresentation.
{FOOT}"""


BUILDERS = {
    "MASTER_INDEX.md": m_index,
    "MASTER_DOCUMENT_REGISTER.md": m_document_register,
    "MASTER_ROADMAP.md": m_roadmap,
    "MASTER_CROSS_REFERENCE.md": m_cross_reference,
    "MASTER_GOVERNANCE_MAP.md": m_governance_map,
    "MASTER_FINANCIAL_MAP.md": m_financial_map,
    "MASTER_ATLAS_MAP.md": m_atlas_map,
    "MASTER_BRAND_MAP.md": m_brand_map,
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    # The registers are themselves declared deliverables of 00_Programme_Governance,
    # so writing them changes the counts they report. Iterate to a fixed point.
    written, passes = 0, 0
    for passes in range(1, 5):
        drift = []
        for name, fn in sorted(BUILDERS.items()):
            path, data = GOV / name, fn().encode("utf-8")
            if path.exists() and hashlib.sha256(path.read_bytes()).digest() == \
                    hashlib.sha256(data).digest():
                continue
            drift.append(name)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                written += 1
        if not drift:
            break
        if args.check:
            print(f"DRIFT: {len(drift)} master register(s) stale: {', '.join(drift)}")
            return 1
    else:
        print("ERROR: master registers did not converge in 4 passes")
        return 1

    if args.check:
        print(f"OK: {len(BUILDERS)} master registers current")
        return 0

    print(f"master registers : {len(BUILDERS)}")
    print(f"writes           : {written} over {passes} pass(es)")
    print("converged        : yes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
