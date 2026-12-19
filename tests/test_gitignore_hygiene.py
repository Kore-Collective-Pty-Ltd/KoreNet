"""Regression coverage for newline-clean secret/artifact ignore rules.

The root .gitignore previously had dozens of rules concatenated onto one very
long first line. Git parsed that line as a single inert pattern, so credential
and payroll-artifact exclusions that appeared to be present did not actually
protect new files.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _is_ignored(repo: Path, relative: str) -> bool:
    probe = repo / relative
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text("probe", encoding="utf-8")
    out = subprocess.check_output(
        ["git", "ls-files", "--exclude-standard", "--others", "--", relative],
        cwd=repo,
        text=True,
    )
    return not out.strip()


def test_gitignore_has_no_concatenated_megiline():
    lines = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert lines, ".gitignore is empty"
    assert max(len(line) for line in lines) < 180
    assert not any(line.startswith(" !") for line in lines)


def test_secret_artifact_rules_are_active(tmp_path):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_bytes((REPO_ROOT / ".gitignore").read_bytes())

    ignored = {
        "kapi-ctx/_kore_secrets_revert.json": True,
        "kapi-ctx2/_kore_secrets_revert.json": True,
        "config/payments/genesis-inaugural-2026/payroll-12m-schedule-FULL-LOCAL-ONLY.json": True,
        "ace-april.b64": True,
        ".secrets/probe.json": True,
        "_pg_patch.json": True,
        "sec_patch.json": True,
        "certificate_secret.yaml": True,
        "kapi-ctx/_mlg_patch.json": True,
        ".github/workflows/new-workflow.yml": False,
        "deploy/k8s/example.yaml": False,
    }
    for relative, expected in ignored.items():
        assert _is_ignored(tmp_path, relative) is expected, relative
