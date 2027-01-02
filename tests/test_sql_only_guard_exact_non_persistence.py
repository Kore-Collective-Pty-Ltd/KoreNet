"""Regression coverage for the narrowly scoped SQL-only guard exceptions."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "sql_only_guard", ROOT / "Scripts" / "guards" / "check_no_postgres.py"
)
assert SPEC and SPEC.loader
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


@pytest.mark.parametrize("path,line", sorted(guard.EXACT_NON_PERSISTENCE_LINES))
def test_only_exact_reviewed_line_is_allowed(path, line):
    assert any(pattern.search(line) for pattern, _ in guard.PATTERNS)
    assert guard.allowed(path, line)
    assert guard.allowed(path, line + "\n")
    assert not guard.allowed(path, line + " # modified")
    assert not guard.allowed("services/unrelated/Dockerfile", line)


def test_exact_non_persistence_allowlist_matches_only_path_and_line(monkeypatch):
    path = "tests/fixtures/guard-note.txt"
    line = "Historical " + "port " + "5432 reference; no database connection."
    monkeypatch.setattr(guard, "EXACT_NON_PERSISTENCE_LINES", {(path, line)})

    assert any(pattern.search(line) for pattern, _ in guard.PATTERNS)
    assert guard.allowed(path, line)
    assert guard.allowed(path, line + "\n")
    assert not guard.allowed(path, line + " changed")
    assert not guard.allowed("tests/fixtures/other.txt", line)


def test_no_driver_install_in_legacy_wallet_and_bridge_recipes():
    for filename in (
        "Dockerfile.universal-omniversal-wallet",
        "Dockerfile.vale-omniversal-liquidity-bridge",
    ):
        path = ROOT / "Infrastructure" / "blockchain" / filename
        for line in path.read_text(encoding="utf-8").splitlines():
            assert not any(pattern.search(line) for pattern, _ in guard.PATTERNS)


def test_driver_install_still_denied_even_in_reviewed_executor_path():
    line = "RUN pip install " + "psy" + "copg2-binary"
    path = "Tools/runbook-executor/Dockerfile.merged"
    assert any(pattern.search(line) for pattern, _ in guard.PATTERNS)
    assert not guard.allowed(path, line)


def test_reviewed_path_cannot_fall_through_to_generic_exemptions():
    path = "Tools/runbook-executor/Dockerfile.merged"
    install = "RUN pip install " + "psy" + "copg2-binary # Blockscout"
    assertion = "RUN python -c \"assert find_spec('psy" + "copg') is None\""
    for line in (install, assertion):
        assert any(pattern.search(line) for pattern, _ in guard.PATTERNS)
        assert not guard.allowed(path, line)
