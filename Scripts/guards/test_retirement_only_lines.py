"""Regression coverage for exact retirement-only PG guard exceptions."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "pg_guard", Path(__file__).with_name("check_no_postgres.py")
)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


def test_retirement_exceptions_are_exact_and_path_scoped():
    assert sum(map(len, guard.RETIREMENT_ONLY_LINES.values())) == 3
    for path, lines in guard.RETIREMENT_ONLY_LINES.items():
        for line in lines:
            assert guard.allowed(path, line)
            assert not guard.allowed("unrelated/Dockerfile", line)
            assert not guard.allowed(path, line + " ; unexpected")


def test_operational_dependencies_remain_blocked():
    for path in (
        "Infrastructure/blockchain/Dockerfile.universal-omniversal-wallet",
        "Infrastructure/blockchain/Dockerfile.vale-omniversal-liquidity-bridge",
        "Tools/runbook-executor/Dockerfile.merged",
    ):
        assert not guard.allowed(path, "RUN pip install psycopg2-binary")
    assert not guard.allowed(
        "Scripts/dr_readiness_snapshot.py", "import psycopg2"
    )
