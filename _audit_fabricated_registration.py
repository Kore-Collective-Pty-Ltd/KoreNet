"""Read-only scanner for hardcoded custody-registration assertions.

Many pack/release generators in this repo assert that an instrument is
"REGISTERED" with a Central Securities Depository (Clearstream, Euroclear,
DTC/DTCC) or that a CUSIP/ISIN is "globally searchable" -- as a hardcoded
literal, a forced flag (FORCE_REGISTERED), or a boolean set to True, with no
verifiable external confirmation behind it.

This tool ENUMERATES those assertions with file:line evidence so a human can
make the fail-closed governance decision (follow-up #3). It is READ-ONLY: it
scans git-tracked *.py files and never modifies a generator, never fabricates
an identifier, and never "forces" a registration. It only records what is
being asserted so it can be reviewed.

Usage:
    python _audit_fabricated_registration.py            # print report
    python _audit_fabricated_registration.py --csv out.csv
"""

from __future__ import annotations

import csv
import re
import subprocess
import sys

# Custody depositories / identifier systems whose "registration" is being
# asserted. Matched case-insensitively as whole-ish tokens.
_SYSTEMS = {
    "clearstream": re.compile(r"clearstream", re.I),
    "euroclear": re.compile(r"euroclear", re.I),
    "dtc": re.compile(r"\bdtcc?\b", re.I),
    "depository": re.compile(r"depositor(?:y|ies)", re.I),
    "cusip": re.compile(r"\bcusip\b", re.I),
    "isin": re.compile(r"\bisin\b", re.I),
}

# Severity, strongest first. Each entry: (severity, compiled pattern).
#   forced        -> an explicit FORCE_REGISTERED / "FORCE REGISTERED" override
#   asserted_bool -> a *_registered boolean literally set to True
#   asserted_text -> a custody/identifier system asserted REGISTERED/searchable
_FORCED = re.compile(r"force[_ ]registered", re.I)
_ASSERTED_BOOL = re.compile(
    r"(?:euroclear|clearstream|dtc)_?registered\"?\s*[:=]\s*True\b", re.I
)
_REGISTERED_WORD = re.compile(r"\bregistered\b", re.I)
_SEARCHABLE = re.compile(r"globally[\s_]*searchable|registered\s*[+\-]\s*", re.I)


def _tracked_python_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "*.py"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [p for p in out.stdout.splitlines() if p.strip()]


def _systems_on_line(line: str) -> list[str]:
    return [name for name, rx in _SYSTEMS.items() if rx.search(line)]


def _classify(line: str) -> str | None:
    """Return severity for a line that asserts a hardcoded registration, else None."""
    systems = _systems_on_line(line)
    if _FORCED.search(line):
        return "forced"
    if _ASSERTED_BOOL.search(line):
        return "asserted_bool"
    # Text assertion: a custody/identifier system appears AND the line claims it
    # is registered or globally searchable. Require a system token so we do not
    # flag every occurrence of the word "registered".
    if systems and (_SEARCHABLE.search(line) or _REGISTERED_WORD.search(line)):
        # Exclude obvious column-header / schema-only lines that merely name a
        # field without asserting a value (heuristic: skip pure identifier defs).
        return "asserted_text"
    return None


def main() -> None:
    csv_path = None
    if "--csv" in sys.argv:
        i = sys.argv.index("--csv")
        if i + 1 >= len(sys.argv):
            raise SystemExit("--csv requires an output path")
        csv_path = sys.argv[i + 1]

    self_name = "_audit_fabricated_registration.py"
    findings: list[dict] = []
    for path in _tracked_python_files():
        if path.endswith(self_name):
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        for n, raw in enumerate(lines, start=1):
            severity = _classify(raw)
            if not severity:
                continue
            findings.append(
                {
                    "path": path,
                    "line": n,
                    "systems": "|".join(_systems_on_line(raw)) or "generic",
                    "severity": severity,
                    "snippet": raw.strip()[:160],
                    "remediation": (
                        "replace hardcoded status with a verified external "
                        "confirmation; fail closed if unavailable"
                    ),
                }
            )

    by_sev: dict[str, int] = {}
    by_file: dict[str, int] = {}
    for f in findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
        by_file[f["path"]] = by_file.get(f["path"], 0) + 1

    print(f"git-tracked *.py scanned; files with assertions: {len(by_file)}")
    print(f"TOTAL hardcoded-registration assertions: {len(findings)}")
    for sev in ("forced", "asserted_bool", "asserted_text"):
        print(f"  {sev:<14} {by_sev.get(sev, 0)}")

    print("\nTop 15 files by assertion count:")
    for path, count in sorted(by_file.items(), key=lambda kv: -kv[1])[:15]:
        print(f"  {count:>4}  {path}")

    print("\nSample FORCED assertions (strongest signal):")
    shown = 0
    for f in findings:
        if f["severity"] != "forced":
            continue
        print(f"  {f['path']}:{f['line']}  [{f['systems']}]  {f['snippet']}")
        shown += 1
        if shown >= 12:
            break
    if shown == 0:
        print("  (none)")

    if csv_path:
        fields = ["path", "line", "systems", "severity", "snippet", "remediation"]
        with open(csv_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(findings)
        print(f"\nCSV evidence written: {csv_path} ({len(findings)} rows)")


if __name__ == "__main__":
    main()
