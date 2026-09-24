#!/usr/bin/env python3
"""Validate the AFRA Global estate.

Checks that must pass before any export or publication:
  1. Generated files match their source of truth (no drift).
  2. Every internal markdown link resolves.
    3. Authored documents have populated metadata, DOC-00 sections and body content.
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
REQUIRED_METADATA = ("Title", "Document ID", "Version", "Status", "Purpose", "Owner")
METADATA_ALIASES = {name.casefold(): name for name in REQUIRED_METADATA}
METADATA_ALIASES.update({
    "accountable role": "Owner",
    "proposed accountable role": "Owner",
})
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
PLACEHOLDER = re.compile(
    r"(?:todo|tbd|tbc|pending|unset|placeholder|insert(?: text| content)?(?: here)?|"
    r"to be (?:completed|written|added|determined)|n/?a|none)[.!?]*", re.I
)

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


def visible_lines(text: str) -> list[str]:
    """Exclude comments and fenced examples from document structure checks."""
    text = re.sub(r"<!--[\s\S]*?-->", lambda match: "\n" * match[0].count("\n"), text)
    lines = []
    fence = ""
    for line in text.splitlines():
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}\s*", line):
                fence = ""
            lines.append("")
        elif marker:
            fence = marker[1]
            lines.append("")
        else:
            lines.append(line)
    return lines


def plain(text: str) -> str:
    return re.sub(r"[*_`]", "", text).strip()


def populated(text: str) -> bool:
    text = plain(text).strip(" >-\t")
    return bool(re.search(r"\w", text)) and not PLACEHOLDER.fullmatch(text)


def table_cells(line: str) -> list[str]:
    return [plain(cell) for cell in line.strip().strip("|").split("|")]


def table_separator(line: str) -> bool:
    cells = table_cells(line)
    return "|" in line and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def has_content(lines: list[str]) -> bool:
    """Accept explanatory text, links or populated rows, never table scaffolding."""
    for index, line in enumerate(lines):
        if HEADING.match(line) or table_separator(line):
            continue
        if "|" in line:
            if index + 1 < len(lines) and table_separator(lines[index + 1]):
                continue
            cells = table_cells(line)
            if sum(bool(re.search(r"\w", cell)) for cell in cells) >= 2 and any(
                populated(cell) for cell in cells
            ):
                return True
        elif populated(re.sub(r"^\s*(?:[-+*>]|\d+\.)\s+", "", line)):
            return True
    return False


def document_structure(text: str) -> list[str]:
    lines = visible_lines(text)
    headings = []
    for index, line in enumerate(lines):
        match = HEADING.match(line)
        if match:
            name = re.sub(r"^\d+(?:\.\d+)*[.)]?\s+", "", plain(match[2])).upper()
            headings.append((index, len(match[1]), name))

    metadata = {}
    body = lines.copy()
    preamble_end = next((index for index, level, _ in headings if level > 1), len(lines))
    for index, line in enumerate(lines[:preamble_end]):
        cells = table_cells(line) if "|" in line else plain(line).split(":", 1)
        if len(cells) == 2:
            field = METADATA_ALIASES.get(plain(cells[0]).casefold())
            if field:
                metadata.setdefault(field, []).append(cells[1].strip())
                body[index] = ""
                if "|" in line:
                    start, end = index, index + 1
                    while start > 0 and "|" in lines[start - 1]:
                        start -= 1
                    while end < preamble_end and "|" in lines[end]:
                        end += 1
                    body[start:end] = [""] * (end - start)
    if "Title" not in metadata:
        title = next((HEADING.match(line) for line in lines[:preamble_end]
                      if line.startswith("# ")), None)
        if title:
            metadata["Title"] = [plain(title[2])]

    fails = []
    found = set()
    for position, (start, level, name) in enumerate(headings):
        end = next((index for index, other_level, _ in headings[position + 1:]
                    if other_level <= level), len(lines))
        contents = lines[start + 1:end]
        if name in REQUIRED_SECTIONS and level <= 3:
            found.add(name)
            if not has_content(contents):
                fails.append(f"empty {name} (line {start + 1})")
        field = METADATA_ALIASES.get(name.casefold())
        if field and field not in metadata:
            metadata[field] = ["\n".join(contents)] if has_content(contents) else [""]
        if name in REQUIRED_SECTIONS or field or name == "SCOPE":
            body[start:end] = [""] * (end - start)

    for field in REQUIRED_METADATA:
        values = metadata.get(field, [])
        if not values:
            fails.append(f"missing metadata {field}")
        elif not all(populated(value) or (field == "Status" and plain(value).upper() == "PENDING")
                 for value in values):
            fails.append(f"empty metadata {field}")
    missing = [name for name in REQUIRED_SECTIONS if name not in found]
    if missing:
        fails.append(f"missing {', '.join(missing)}")
    if not has_content(body):
        fails.append("missing meaningful body outside metadata and required sections")
    return fails


def check_sections() -> list[str]:
    fails = []
    for document in docs():
        if document.name in GENERATED or document.name in MASTERS:
            continue
        for failure in document_structure(document.read_text(encoding="utf-8")):
            fails.append(f"{document.relative_to(ROOT)}: {failure}")
    return fails


CLAUSE_BOUNDARY = re.compile(r"[.!?;]|\b(?:and|but|however|whereas)\b", re.I)
QUOTED = re.compile(r'''`[^`\n]+`|"[^"\n]+"|“[^”\n]+”|‘[^’\n]+’|(?<!\w)'[^'\n]+' ''', re.X)
DISCLOSURE_PREFIX = re.compile(
    r"\b(?:no evidence (?:that|to (?:claim|assert|say)(?: that)?)|"
    r"(?:do not|must not|may not|cannot|never|don't) "
    r"(?:claim|assert|say|state|write|imply|promise|represent|"
    r"be (?:asserted|claimed|said|stated))(?: that)?|"
    r"(?:prohibited|forbidden|unverified|unconfirmed|unsupported|false|negative)"
    r"(?: (?:claim|statement|assertion|example|wording))?|whether|if)\s*[:=-]?\s*$",
    re.I,
)
DISCLOSURE_SUFFIX = re.compile(
    r"^\s*(?:(?:is|are|remains?) (?:an? )?"
    r"(?:not (?:evidenced|established|supported)|unverified|unconfirmed|"
    r"unsupported|false|prohibited|forbidden)|"
    r"(?:must not|may not|cannot) be (?:used|asserted|claimed|stated))\b",
    re.I,
)
EVIDENCE_CELL = re.compile(
    r"(?:not evidenced|no evidence|unverified|unconfirmed|unsupported|unset|"
    r"prohibited|forbidden|not licensed|not regulated|not audited|"
    r"not recogni[sz]ed)(?:\s*\([^)]*\)|\s*[-–—:]\s*gap E\d+)?[.!]?",
    re.I,
)


def qualified_claim(line: str, start: int, end: int) -> bool:
    """Recognise denial/example framing tied to this claim, not nearby topics."""
    quote = next((match for match in QUOTED.finditer(line)
                  if match.start() <= start and match.end() >= end), None)
    if quote:
        start, end = quote.span()
    before = CLAUSE_BOUNDARY.split(line[:start])[-1]
    after = CLAUSE_BOUNDARY.split(line[end:])[0]
    if DISCLOSURE_PREFIX.search(plain(before)) or DISCLOSURE_SUFFIX.search(plain(after)):
        return True
    if "|" in line[:start] and "|" in line[end:]:
        cell_start = line.rfind("|", 0, start) + 1
        cell_end = line.find("|", end)
        cell = line[cell_start:cell_end].strip().rstrip(".!?")
        next_cell = line[cell_end + 1:].split("|", 1)[0]
        if not CLAUSE_BOUNDARY.search(cell) and EVIDENCE_CELL.fullmatch(plain(next_cell)):
            return True
    return False


def example_column(lines: list[str], line_number: int, offset: int) -> bool:
    if not lines[line_number].lstrip().startswith("|"):
        return False
    start = line_number
    while start > 0 and lines[start - 1].lstrip().startswith("|"):
        start -= 1
    if start + 1 >= line_number or not table_separator(lines[start + 1]):
        return False
    columns = table_cells(lines[start])
    column = lines[line_number][:offset].count("|") - 1
    return 0 <= column < len(columns) and columns[column].casefold() in {
        "excluded claim", "prohibited claim", "forbidden claim", "negative example",
    }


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
                offset = m.start() - (text.rfind("\n", 0, m.start()) + 1)
                if (qualified_claim(lines[n], offset, offset + len(m[0]))
                    or example_column(lines, n, offset)):
                    continue
                fails.append(f"{f.relative_to(ROOT)}:{n + 1}: "
                             f"unqualified claim of {label} — Charter Appendix B")
    return fails


def main() -> int:
    checks = [
        ("generator drift", check_drift),
        ("internal links", check_links),
        ("metadata, sections and body (DOC-00)", check_sections),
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
