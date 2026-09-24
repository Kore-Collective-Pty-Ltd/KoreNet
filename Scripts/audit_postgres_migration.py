"""Inventory SQL Server dependencies without connecting to any database."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

EXTENSIONS = {
    ".cs",
    ".csproj",
    ".props",
    ".targets",
    ".config",
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".json",
    ".sql",
    ".yaml",
    ".yml",
    ".bicep",
    ".tf",
    ".ps1",
    ".sh",
    ".txt",
    ".toml",
    ".ini",
    ".env",
}
EXCLUDED_PARTS = {".git", "node_modules", "bin", "obj", ".venv", "venv", "__pycache__"}
RULES = {
    "sqlserver_client": re.compile(
        r"\b(?:UseSqlServer|(?:Microsoft|System)\.Data\.SqlClient|"
        r"Microsoft\.EntityFrameworkCore\.SqlServer|pyodbc|pymssql)\b",
        re.I,
    ),
    "sqlserver_url": re.compile(r"\bmssql(?:\+[a-z0-9_]+)?://", re.I),
    "sqlserver_image": re.compile(r"mcr\.microsoft\.com/mssql/", re.I),
    "sqlserver_endpoint": re.compile(
        r"(?<![a-z0-9.-])(?!ossrdbms-aad\b)[a-z0-9-]+\.database\.windows\.net\b", re.I
    ),
    "sqlserver_configuration": re.compile(
        r"\b(?:SqlServer|SQL_SERVER_URL|MSSQL_[A-Z_]+)\b", re.I
    ),
    "sqlserver_tool": re.compile(r"\b(?:sqlcmd|mssql-tools\d*|pgloader)\b", re.I),
    "sqlserver_node_client": re.compile(
        r"(?:from\s*|require\s*\(\s*|import\s*)[\x22\x27]mssql[\x22\x27]"
        r"|[\x22\x27]mssql[\x22\x27]\s*:",
        re.I,
    ),
    "tsql_dialect": re.compile(
        r"\b(?:nvarchar\s*\(|uniqueidentifier\b|datetime2\b|"
        r"GETUTCDATE\s*\(|NEWID\s*\(|OBJECT_ID\s*\(|"
        r"IDENTITY\s*\(\s*1|sys\.tables\b)|^\s*GO\s*$",
        re.I,
    ),
    "sqlserver_port": re.compile(r"(?<!\d)1433(?!\d)"),
}


def category_for(path: Path, line: str) -> str:
    parts = [part.lower() for part in path.parts]
    if parts[0] in {"korenet.data.migrator", "azure-postgresql-migration"}:
        return "migration_source_review"
    if any("test" in part for part in parts[:-1]) or path.name.startswith("test_"):
        return "test_reference"
    if line.lstrip().startswith(("#", "//", "/*", "*", "--", "<!--")):
        return "comment_reference"
    if "migrations" in parts or "migrations-sql" in parts:
        return "migration_history_review"
    return "code_or_configuration_review"


def scan_file(root: Path, relative: Path) -> list[dict]:
    if (
        relative.suffix.lower() not in EXTENSIONS
        and "dockerfile" not in relative.name.lower()
    ):
        return []
    if any(part.lower() in EXCLUDED_PARTS for part in relative.parts):
        return []
    if relative.as_posix() == "Scripts/audit_postgres_migration.py":
        return []
    findings = []
    with (root / relative).open(encoding="utf-8-sig", errors="strict") as source:
        for number, line in enumerate(source, 1):
            for rule, pattern in RULES.items():
                if pattern.search(line):
                    findings.append(
                        {
                            "path": relative.as_posix(),
                            "line": number,
                            "rule": rule,
                            "category": category_for(relative, line),
                        }
                    )
    return findings


def audit(root: Path, include_untracked: bool = False) -> dict:
    command = ["git", "-C", str(root), "ls-files", "-z", "--cached"]
    if include_untracked:
        command.extend(["--others", "--exclude-standard"])
    result = subprocess.run(command, check=True, capture_output=True)
    paths = sorted(set(result.stdout.decode("utf-8").split("\0")) - {""})
    findings = []
    unreadable = []
    for name in paths:
        relative = Path(name)
        try:
            findings.extend(scan_file(root, relative))
        except (OSError, UnicodeError) as error:
            unreadable.append({"path": name, "errorType": type(error).__name__})
    counts = Counter(finding["category"] for finding in findings)
    pending = any(finding["category"].endswith("_review") for finding in findings)
    return {
        "scope": "tracked_and_nonignored_untracked" if include_untracked else "tracked",
        "status": (
            "REQUIRES_REVIEW" if pending or unreadable else "NO_SQLSERVER_CODE_MATCHES"
        ),
        "liveDatabaseMigrationVerified": False,
        "limitations": [
            "Text matches require review; they do not prove a database is deployed or migrated.",
            "Binary files, dependencies, build output, ignored files and nested repositories are not audited.",
            "Migration history and SQL Server migration-source readers must not be removed blindly.",
        ],
        "categoryCounts": dict(sorted(counts.items())),
        "filesWithFindings": len({finding["path"] for finding in findings}),
        "unreadableFiles": unreadable,
        "findings": findings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--include-untracked", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit(args.root.resolve(), args.include_untracked)
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
        summary = {key: value for key, value in report.items() if key != "findings"}
        print(json.dumps(summary, indent=2))
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
