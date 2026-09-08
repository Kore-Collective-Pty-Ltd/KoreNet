#!/usr/bin/env python3
"""Validate the AFRA Global estate.

Checks that must pass before any export or publication:
  1. Generated files match their source of truth (no drift).
  2. Every internal markdown link resolves.
  3. Every authored document carries the DOC-00 required sections.
  4. No document asserts a Charter Appendix B claim without evidence wording.

Exit 1 on any failure, so it can gate CI.

Usage:
    python AFRA_GLOBAL/_tooling/validate.py
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLING = ROOT / "_tooling"

GENERATED = {
    "README.md", "SCOPE.md", "ROADMAP.md", "OWNERSHIP.md", "DEPENDENCIES.md",
    "STATUS.md", "QUALITY_STANDARD.md", "INDEX.md", "DOCUMENT_MAP.md",
    "GENERATION_LOG.md", "DEPENDENCY_GRAPH.md",
}
MASTERS = {
    "MASTER_INDEX.md", "MASTER_DOCUMENT_REGISTER.md", "MASTER_ROADMAP.md",
    "MASTER_CROSS_REFERENCE.md", "MASTER_GOVERNANCE_MAP.md",
    "MASTER_FINANCIAL_MAP.md", "MASTER_ATLAS_MAP.md", "MASTER_BRAND_MAP.md",
}

REQUIRED_SECTIONS = ["DEPENDENCIES", "REFERENCES", "APPROVALS",
                     "REVISION HISTORY", "CROSS REFERENCES"]

# Charter Appendix B — assertions that need counterparty evidence.
# Subject-anchored: an unanchored /is licensed/ matches "the dataset is licensed",
# and a validator that cries wolf is a validator someone switches off.
SUBJ = r"(?:the )?(?:programme|program|AFRA(?: Global)?|KoreNation|NOMFC|UAK|" \
       r"United African Kingdom|African Central Bank|we|it)"
PROHIBITED = [
    (rf"{SUBJ} (?:is|are) (?:fully )?(?:licensed|regulated|authorised|authorized)\b",
     "licensed/regulated status"),
    (rf"{SUBJ} (?:is|are|has been|have been) audited\b", "audited accounts"),
    (r"\b(?:we|the programme) (?:offers?|provides?|promises?|guarantees?) "
     r"(?:a )?(?:guaranteed|assured) returns?\b", "guaranteed return"),
    (rf"{SUBJ} (?:is|are) (?:government[- ])?(?:approved|endorsed|backed|recognised|recognized)\b",
     "government endorsement"),
    (rf"{SUBJ} (?:is|are) insured\b", "insurance coverage"),
]

# Documents whose subject IS the prohibition list; they quote it legitimately.
EXEMPT = {"CHARTER_OF_ASSUMPTIONS.md", "COMPLIANCE_ENGINE.md",
          "ENTITY_REGISTER.md", "RISK_REGISTER.md", "QUALITY_STANDARD.md",
          "MASTER_FINANCIAL_MAP.md", "MASTER_BRAND_MAP.md"}


def docs() -> list[Path]:
    return sorted(p for p in ROOT.rglob("*.md")
                  if "_tooling" not in p.parts and "exports" not in p.parts)


def check_drift() -> list[str]:
    fails = []
    for script in ("generate_structure.py", "generate_masters.py"):
        r = subprocess.run([sys.executable, str(TOOLING / script), "--check"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            fails.append(f"{script}: {r.stdout.strip() or r.stderr.strip()}")
    return fails


def check_links() -> list[str]:
    fails = []
    for f in docs():
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"\]\((?!https?:)([^)#]+\.md)", text):
            target = (f.parent / m.group(1)).resolve()
            if not target.exists():
                fails.append(f"{f.relative_to(ROOT)} -> {m.group(1)}")
    return fails


def check_sections() -> list[str]:
    fails = []
    for f in docs():
        if f.name in GENERATED or f.name in MASTERS:
            continue
        text = f.read_text(encoding="utf-8")
        # Sections may be numbered ("## 10. DEPENDENCIES") or bare.
        missing = [s for s in REQUIRED_SECTIONS
                   if not re.search(rf"^#{{1,3}}\s+(?:\d+\.\s*)?{re.escape(s)}",
                                    text, re.M | re.I)]
        if missing:
            fails.append(f"{f.relative_to(ROOT)}: missing {', '.join(missing)}")
    return fails


# A match inside a line that also negates or qualifies it is a disclosure, not a
# claim - e.g. a table row "AFRA is recognised by any state | Not evidenced".
QUALIFIER = re.compile(
    r"not evidenced|no evidence|cannot|may not|must not|never|prohibited|"
    r"forbidden|absent|unverified|unconfirmed|\bgap E\d|not recognised|"
    r"not recognized|not licensed|not regulated|not audited|claimed|"
    r"out of scope|without (?:a )?(?:cited|counterparty)|pending|INTERNAL|UNSET|"
    r"App(?:endix)? B|excluded|\bX-\d",
    re.I,
)


def check_prohibited() -> list[str]:
    fails = []
    for f in docs():
        if f.name in EXEMPT:
            continue
        text = f.read_text(encoding="utf-8")
        lines = text.split("\n")
        for pattern, label in PROHIBITED:
            for m in re.finditer(pattern, text, re.I):
                n = text[:m.start()].count("\n")
                if QUALIFIER.search(lines[n]):
                    continue
                fails.append(f"{f.relative_to(ROOT)}:{n + 1}: "
                             f"unqualified claim of {label} — Charter Appendix B")
    return fails


def main() -> int:
    checks = [
        ("generator drift", check_drift),
        ("internal links", check_links),
        ("required sections (DOC-00)", check_sections),
        ("prohibited assertions (Appendix B)", check_prohibited),
    ]
    total = 0
    for name, fn in checks:
        fails = fn()
        total += len(fails)
        mark = "OK  " if not fails else "FAIL"
        print(f"{mark} {name}: {len(fails)} issue(s)")
        for x in fails[:15]:
            print(f"       {x}")
        if len(fails) > 15:
            print(f"       ... and {len(fails) - 15} more")

    print(f"\n{'PASS' if total == 0 else 'FAIL'} — {total} issue(s) across "
          f"{len(docs())} documents")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
