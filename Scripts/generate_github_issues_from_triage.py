#!/usr/bin/env python3
"""
Generate GitHub issue markdowns and a compact triage summary from a triage CSV.

Usage:
<<<<<<< Updated upstream
  python Scripts/generate_github_issues_from_triage.py --triage reports/triage_incomplete_tasks_20250926.csv --top 15
=======
  python scripts/generate_github_issues_from_triage.py --triage reports/triage_incomplete_tasks_20250926.csv --top 15
>>>>>>> Stashed changes
"""

import argparse
import csv
from pathlib import Path
from datetime import datetime, timezone


def load_triage(path: Path):
    rows = []
    with path.open(encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            rows.append(r)
    return rows


def generate_issue_md(row, idx):
    title = f"[{row['priority']}] {Path(row['file']).name} - {row['keyword']}"
    body = []
    body.append(f"**Priority:** {row['priority']}")
    body.append(f"**Score:** {row['score']}")
    body.append(f"**File:** {row['file']}")
    body.append(f"**Keyword:** {row['keyword']}")
    body.append("")
    body.append("**Snippet:**")
    body.append("```")
    body.append(row["snippet"][:1000])
    body.append("```")
    body.append("")
    body.append("**Suggested Action:**")
    body.append(row.get("suggested_action", "Review and triage."))
    body.append("")
    body.append("**Suggested Owner:**")
    body.append("- @team-payments")
    body.append("- @team-infra")
    body.append("")
    body.append("**Notes:**")
    body.append("- Add unit/integration tests where relevant")
    body.append("- If secrets are involved, rotate and store in Key Vault")

    md = f"# {title}\n\n" + "\n".join(body)
    return title, md


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--triage", required=True)
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()

    triage_path = Path(args.triage)
    assert triage_path.exists(), f"Triage CSV not found: {triage_path}"

    rows = load_triage(triage_path)
    top_rows = rows[: args.top]

    gh_dir = Path("github_issues")
    gh_dir.mkdir(exist_ok=True)

    summary_lines = []
    summary_lines.append(f"# Triage Summary - Top {len(top_rows)} Items")
    summary_lines.append(f"Generated: {datetime.now(timezone.utc).isoformat()}Z")
    summary_lines.append("")

    for i, r in enumerate(top_rows, start=1):
        title, md = generate_issue_md(r, i)
        fname = gh_dir / f"{i:02d}_{Path(r['file']).name.replace(' ', '_')}.md"
        with fname.open("w", encoding="utf-8") as fh:
            fh.write(md)

        summary_lines.append(
            f"{i}. [{r['priority']}] {Path(r['file']).name} - {r['keyword']} - Suggested: {r.get('suggested_action','')}"
        )

    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    summary_file = (
        reports_dir / f"triage_summary_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    )
    with summary_file.open("w", encoding="utf-8") as fh:
        fh.write("\n".join(summary_lines))

    print(
        f"Wrote {len(top_rows)} issue markdown files to {gh_dir} and summary to {summary_file}"
    )


if __name__ == "__main__":
    main()
