#!/usr/bin/env python3
"""
Generate a prioritized triage CSV from a compliance audit JSON.

Usage:
  python Scripts/generate_triage_csv.py --input ../compliance_audit_report_20250926_041215.json --output ../reports/triage_incomplete_tasks_20250926.csv

The script computes a simple priority score and maps it to High/Medium/Low.
"""

import argparse
import csv
import json
from pathlib import Path


def score_entry(entry):
    kw = entry.get("keyword", "").upper()
    fname = entry.get("file", "")
    score = 0
    if kw == "INCOMPLETE":
        score += 3
    elif kw in ("TODO", "FIXME"):
        score += 2
    elif kw == "NOT_IMPLEMENTED":
        score += 3
    elif kw == "production":
        score += 1

    # boost for critical-looking filenames
    critical_tags = [
        "execute_",
        "transfer",
        "settlement",
        "vault",
        "production",
        "fix_",
        "korechain",
        "ledger",
        "k8s",
        "koreid",
        "symbolic",
    ]
    for t in critical_tags:
        if t in fname.lower():
            score += 2
            break

    # boost for infra/secrets files
    if any(
        p in fname.lower()
        for p in (
            "k8s\\",
            "k8s/",
            "secrets.yaml",
            "k8s\secrets.yaml",
            "k8s\\secrets.yaml",
            "k8s",
        )
    ):
        score += 2

    return score


def priority_label(score):
    if score >= 6:
        return "HIGH"
    if score >= 4:
        return "MEDIUM"
    return "LOW"


def suggested_action_for(entry):
    kw = entry.get("keyword", "").upper()
    fname = entry.get("file", "")
    if "INCOMPLETE" in kw or "NOT_IMPLEMENTED" in kw:
        return "Investigate and complete implementation; add tests; gate behind feature flag if required."
    if "TODO" in kw or "FIXME" in kw:
        return (
            "Review TODO; create issue with owner; implement or defer with rationale."
        )
    if "production" in kw:
        return "Replace placeholder values (secrets, addresses, certs) before production; store secrets in Key Vault."
    return "Review and triage."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to compliance audit JSON")
    parser.add_argument("--output", required=True, help="Path to output CSV")
    args = parser.parse_args()

    inp = Path(args.input)
    outp = Path(args.output)
    outp.parent.mkdir(parents=True, exist_ok=True)

    data = json.loads(inp.read_text(encoding="utf-8"))
    tasks = data.get("incomplete_tasks", [])

    rows = []

    # Add one top-level critical row for the SARB missing import if present in regulatory_status
    rs = data.get("regulatory_status", {})
    sarb = rs.get("SARB", {})
    missing = sarb.get("missing_components", []) if isinstance(sarb, dict) else []
    for m in missing:
        if m.get("component") == "SARB_CERTIFICATE_LOADER":
            rows.append(
                {
                    "priority": "CRITICAL",
                    "score": 9,
                    "file": m.get("error", "symbolic/core/sa_regulatory_authority.py"),
                    "keyword": "MISSING_COMPONENT",
                    "snippet": m.get("error", ""),
                    "suggested_action": "Fix import error in symbolic.core.sa_regulatory_authority or adjust package exports; run unit tests covering SARB loader.",
                }
            )
            break

    for t in tasks:
        sc = score_entry(t)
        pr = priority_label(sc)
        rows.append(
            {
                "priority": pr,
                "score": sc,
                "file": t.get("file", ""),
                "keyword": t.get("keyword", ""),
                "snippet": t.get("snippet", "").replace("\n", " ").strip(),
                "suggested_action": suggested_action_for(t),
            }
        )

    # Sort rows by score desc, then priority
    rows_sorted = sorted(rows, key=lambda r: (-r["score"], r["priority"]))

    with outp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "priority",
                "score",
                "file",
                "keyword",
                "snippet",
                "suggested_action",
            ],
        )
        writer.writeheader()
        for r in rows_sorted:
            writer.writerow(r)

    print(f"Wrote triage CSV: {outp} ({len(rows_sorted)} rows)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Generate a prioritized triage CSV from a compliance audit JSON.

Usage:
  python Scripts/generate_triage_csv.py --input ../compliance_audit_report_20250926_041215.json --output ../reports/triage_incomplete_tasks_20250926.csv

The script computes a simple priority score and maps it to High/Medium/Low.
"""

import argparse
import csv
import json
from pathlib import Path


def score_entry(entry):
    kw = entry.get("keyword", "").upper()
    fname = entry.get("file", "")
    score = 0
    if kw == "INCOMPLETE":
        score += 3
    elif kw in ("TODO", "FIXME"):
        score += 2
    elif kw == "NOT_IMPLEMENTED":
        score += 3
    elif kw == "production":
        score += 1

    # boost for critical-looking filenames
    critical_tags = [
        "execute_",
        "transfer",
        "settlement",
        "vault",
        "production",
        "fix_",
        "korechain",
        "ledger",
        "k8s",
        "koreid",
        "symbolic",
    ]
    for t in critical_tags:
        if t in fname.lower():
            score += 2
            break

    # boost for infra/secrets files
    # Use only forward-slash and generic tokens to avoid backslash escape warnings on Windows
    if any(p in fname.lower() for p in ("k8s\\", "k8s/", "secrets.yaml", "k8s")):
        score += 2

    return score


def priority_label(score):
    if score >= 6:
        return "HIGH"
    if score >= 4:
        return "MEDIUM"
    return "LOW"


def suggested_action_for(entry):
    kw = entry.get("keyword", "").upper()
    fname = entry.get("file", "")
    if "INCOMPLETE" in kw or "NOT_IMPLEMENTED" in kw:
        return "Investigate and complete implementation; add tests; gate behind feature flag if required."
    if "TODO" in kw or "FIXME" in kw:
        return (
            "Review TODO; create issue with owner; implement or defer with rationale."
        )
    if "production" in kw:
        return "Replace placeholder values (secrets, addresses, certs) before production; store secrets in Key Vault."
    return "Review and triage."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to compliance audit JSON")
    parser.add_argument("--output", required=True, help="Path to output CSV")
    args = parser.parse_args()

    inp = Path(args.input)
    outp = Path(args.output)
    outp.parent.mkdir(parents=True, exist_ok=True)

    data = json.loads(inp.read_text(encoding="utf-8"))
    tasks = data.get("incomplete_tasks", [])

    rows = []

    # Add one top-level critical row for the SARB missing import if present in regulatory_status
    rs = data.get("regulatory_status", {})
    sarb = rs.get("SARB", {})
    missing = sarb.get("missing_components", []) if isinstance(sarb, dict) else []
    for m in missing:
        if m.get("component") == "SARB_CERTIFICATE_LOADER":
            rows.append(
                {
                    "priority": "CRITICAL",
                    "score": 9,
                    "file": m.get("error", "symbolic/core/sa_regulatory_authority.py"),
                    "keyword": "MISSING_COMPONENT",
                    "snippet": m.get("error", ""),
                    "suggested_action": "Fix import error in symbolic.core.sa_regulatory_authority or adjust package exports; run unit tests covering SARB loader.",
                }
            )
            break

    for t in tasks:
        sc = score_entry(t)
        pr = priority_label(sc)
        rows.append(
            {
                "priority": pr,
                "score": sc,
                "file": t.get("file", ""),
                "keyword": t.get("keyword", ""),
                "snippet": t.get("snippet", "").replace("\n", " ").strip(),
                "suggested_action": suggested_action_for(t),
            }
        )

    # Sort rows by score desc, then priority
    rows_sorted = sorted(rows, key=lambda r: (-r["score"], r["priority"]))

    with outp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "priority",
                "score",
                "file",
                "keyword",
                "snippet",
                "suggested_action",
            ],
        )
        writer.writeheader()
        for r in rows_sorted:
            writer.writerow(r)

    print(f"Wrote triage CSV: {outp} ({len(rows_sorted)} rows)")


if __name__ == "__main__":
    main()
