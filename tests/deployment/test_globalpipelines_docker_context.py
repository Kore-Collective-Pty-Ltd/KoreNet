"""Regression tests for the GlobalPipelines Docker build context."""

import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ATTESTATION = (
    "artifacts/virtual_card_readiness/2026-05/"
    "emergency_payroll_virtual_cards_attestation_payload.json"
)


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
        if "*" not in source and not (ROOT / source).exists():
            missing.append(source)

    assert missing == []
