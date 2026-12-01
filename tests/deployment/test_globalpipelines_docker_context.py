"""Regression tests for the GlobalPipelines Docker build context."""

import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ATTESTATION = (
    "artifacts/virtual_card_readiness/2026-05/"
    "emergency_payroll_virtual_cards_attestation_payload.json"
)
BLOCKED_DRIVERS = "psycopg psycopg-binary psycopg2 psycopg2-binary asyncpg pg8000"


def test_card_attestation_is_tracked_and_reincluded_in_build_context():
    ignore_lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
    required = [
        "!artifacts/",
        "artifacts/*",
        "!artifacts/virtual_card_readiness/",
        "artifacts/virtual_card_readiness/*",
        "!artifacts/virtual_card_readiness/2026-05/",
        "artifacts/virtual_card_readiness/2026-05/*",
        f"!{ATTESTATION}",
    ]
    positions = [ignore_lines.index(line) for line in required]

    assert positions == sorted(positions)
    assert (ROOT / ATTESTATION).is_file()


def test_globalpipelines_dockerfile_copies_only_the_attestation_artifact():
    dockerfile = (ROOT / "deploy/globalpipelines/Dockerfile").read_text(
        encoding="utf-8"
    )

    assert f"COPY {ATTESTATION} /app/{ATTESTATION}" in dockerfile
    assert "COPY artifacts/ /app/artifacts/" not in dockerfile


def test_globalpipelines_runtime_requirements_exclude_only_postgresql_drivers():
    from packaging.requirements import Requirement
    from packaging.utils import canonicalize_name

    def names(path):
        lines = path.read_text(encoding="utf-8").splitlines()
        return {
            canonicalize_name(Requirement(line.split("#", 1)[0].strip()).name)
            for line in lines
            if line.split("#", 1)[0].strip()
        }

    blocked = set(BLOCKED_DRIVERS.split())
    runtime = names(ROOT / "deploy/globalpipelines/requirements.txt")
    assert runtime == names(ROOT / "requirements.txt") - blocked
    assert runtime.isdisjoint(blocked)
    assert {"pyodbc", "azure-identity", "redis"} <= runtime
    dockerfile = (ROOT / "deploy/globalpipelines/Dockerfile").read_text(
        encoding="utf-8"
    )
    assert (
        "COPY deploy/globalpipelines/requirements.txt /app/requirements.txt"
        in dockerfile
    )
    assert "COPY requirements.txt /app/requirements.txt" not in dockerfile
    # df5d2972ec: base restored to python:3.12-slim (trixie) for pydeps glibc
    # compatibility — bookworm (glibc 2.36) breaks libltdl.so.7 GLIBC_2.38.
    assert dockerfile.count("FROM python:3.12-slim AS ") == 2
    assert "PostgreSQL drivers are prohibited" in dockerfile
    assert 'LABEL org.opencontainers.image.revision="${SOURCE_SHA}"' in dockerfile


def test_globalpipelines_dockerfile_copies_pipeline_treasury_sources():
    dockerfile = (ROOT / "deploy/globalpipelines/Dockerfile").read_text(
        encoding="utf-8"
    )
    required = [
        "config/treasury/pipeline-project-treasury.proposal.yaml",
        "config/treasury/treasury-accounts-global.yaml",
    ]

    for source in required:
        assert (ROOT / source).is_file()
        assert f"COPY {source} /app/{source}" in dockerfile


def test_globalpipelines_dockerfile_copies_korebank_pipeline_release():
    dockerfile = (ROOT / "deploy/globalpipelines/Dockerfile").read_text(
        encoding="utf-8"
    )
    source = "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"

    assert (ROOT / source).is_file()
    assert f"COPY {source} /app/{source}" in dockerfile


def test_runbook_executor_dockerfile_copy_sources_exist():
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    missing = []

    for line in dockerfile.splitlines():
        if not line.startswith("COPY ") or "--from=" in line:
            continue
        source = shlex.split(line)[1]
        # payload-context/ is materialised from runtime-payload-manifest.txt by
        # Scripts/deploy/stage_runbook_executor_context.py; it is never in the repo.
        if source.rstrip("/") == "payload-context":
            continue
        if "*" not in source and not (ROOT / source).exists():
            missing.append(source)

    assert missing == []
    assert (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").is_file()
