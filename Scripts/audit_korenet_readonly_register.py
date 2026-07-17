#!/usr/bin/env python3
"""Audit repo sources for KoreNet read-only register drift.

This validator is intentionally repo-anchored rather than cluster-anchored.
It scans source manifests, generators, and selected documentation for:
- known stub image patterns that should be remediated,
- exceptions that are intentionally allowed, and
- inventory drift where the narrative report disagrees with current source-of-truth files.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INVENTORY = REPO_ROOT / "docs" / "ops" / "korenet-readonly-register-inventory-2026-06-02.json"
EXCLUDED_PARTS = {".git", ".tmp", "node_modules", "bower_components", "__pycache__"}
WARN_ONLY_CHECKS = {"african-ai-legacy-stubs"}


@dataclass
class Finding:
    severity: str
    check: str
    path: str
    detail: str


class AuditError(RuntimeError):
    """Raised when audit setup fails."""


def read_text_best_effort(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def load_inventory(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise AuditError(f"Inventory file not found: {path}")
    return json.loads(read_text_best_effort(path))


def is_excluded(path: Path) -> bool:
    return any(part in EXCLUDED_PARTS for part in path.parts)


def expand_globs(patterns: Iterable[str]) -> list[Path]:
    matches: set[Path] = set()
    for pattern in patterns:
        matches.update(path for path in REPO_ROOT.glob(pattern) if path.is_file() and not is_excluded(path))
    return sorted(matches)


def relative_path(path: Path) -> str:
    return path.relative_to(REPO_ROOT).as_posix()


def iter_yaml_image_refs(node: Any, *, key_hint: str | None = None) -> Iterable[tuple[str, str, str | None]]:
    if isinstance(node, dict):
        image = node.get("image")
        if isinstance(image, str):
            container_name = node.get("name") if isinstance(node.get("name"), str) else None
            yield (key_hint or "image", image, container_name)

        edge_image = node.get("edgeImage")
        if isinstance(edge_image, str):
            yield (key_hint or "edgeImage", edge_image, None)

        for key, value in node.items():
            next_hint = f"{key_hint}.{key}" if key_hint else str(key)
            yield from iter_yaml_image_refs(value, key_hint=next_hint)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            next_hint = f"{key_hint}[{index}]" if key_hint else f"[{index}]"
            yield from iter_yaml_image_refs(value, key_hint=next_hint)


def scan_yaml_file(path: Path, target_image: str, allowed_container_names: set[str]) -> list[str]:
    findings: list[str] = []
    text = read_text_best_effort(path)
    try:
        docs = list(yaml.safe_load_all(text))
    except yaml.YAMLError as exc:
        return scan_text_file(path, target_image)

    for doc_index, document in enumerate(docs):
        if document is None:
            continue
        for ref_key, image, container_name in iter_yaml_image_refs(document):
            if image != target_image:
                continue
            if container_name and container_name in allowed_container_names:
                continue
            location = f"doc {doc_index + 1}, {ref_key}"
            if container_name:
                location += f", container {container_name}"
            findings.append(location)
    return findings


def scan_text_file(path: Path, target_image: str) -> list[str]:
    text = read_text_best_effort(path)
    findings: list[str] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if target_image in line:
            findings.append(f"line {line_number}")
    return findings


def audit_stub_images(inventory: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []

    for check in inventory.get("stubImageChecks", []):
        check_name = check["name"]
        severity = "warn" if check_name in WARN_ONLY_CHECKS else "error"
        target_image = check["image"]
        allow_files = set(check.get("allowFiles", []))
        allow_container_names = set(check.get("allowContainerNames", []))
        files = expand_globs(check.get("globs", []))

        for path in files:
            rel = relative_path(path)
            if rel in allow_files:
                continue

            suffix = path.suffix.lower()
            if suffix in {".yaml", ".yml"}:
                file_findings = scan_yaml_file(path, target_image, allow_container_names)
            else:
                file_findings = scan_text_file(path, target_image)

            for detail in file_findings:
                findings.append(
                    Finding(
                        severity=severity,
                        check=check_name,
                        path=rel,
                        detail=f"{target_image} at {detail}",
                    )
                )

    return findings


def audit_inventory_drift(inventory: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    for host_entry in inventory.get("reconciledReportedMissingHosts", []):
        host = host_entry["host"]
        for source in host_entry.get("sourcePaths", []):
            source_path = REPO_ROOT / Path(source)
            if not source_path.exists():
                findings.append(
                    Finding(
                        severity="error",
                        check="inventory-source-missing",
                        path=source,
                        detail=f"expected canonical source for {host} is missing from the repo",
                    )
                )
    return findings


def render_console(findings: list[Finding]) -> str:
    if not findings:
        return "KoreNet read-only register audit: no findings.\n"

    lines = ["KoreNet read-only register audit findings:"]
    for finding in findings:
        lines.append(f"- [{finding.severity.upper()}] {finding.check}: {finding.path} — {finding.detail}")
    return "\n".join(lines) + "\n"


def write_github_summary(findings: list[Finding], summary_path: Path) -> None:
    lines = ["## KoreNet register audit", ""]
    if not findings:
        lines.append("- No findings detected.")
    else:
        error_count = sum(1 for finding in findings if finding.severity == "error")
        warn_count = sum(1 for finding in findings if finding.severity == "warn")
        lines.extend(
            [
                f"- Errors: **{error_count}**",
                f"- Warnings: **{warn_count}**",
                "",
                "| Severity | Check | Path | Detail |",
                "|---|---|---|---|",
            ]
        )
        for finding in findings:
            lines.append(
                f"| {finding.severity.upper()} | `{finding.check}` | `{finding.path}` | {finding.detail} |"
            )
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--inventory",
        type=Path,
        default=DEFAULT_INVENTORY,
        help="Path to the register inventory JSON file.",
    )
    parser.add_argument(
        "--github-summary",
        type=Path,
        default=None,
        help="Optional path to write a GitHub step summary markdown file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero when error-level findings are present.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        inventory = load_inventory(args.inventory)
    except AuditError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    findings = audit_stub_images(inventory)
    findings.extend(audit_inventory_drift(inventory))
    findings.sort(key=lambda item: (item.severity, item.check, item.path, item.detail))

    sys.stdout.write(render_console(findings))

    if args.github_summary is not None:
        write_github_summary(findings, args.github_summary)

    has_errors = any(finding.severity == "error" for finding in findings)
    if args.strict and has_errors:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
