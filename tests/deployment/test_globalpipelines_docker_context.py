"""Regression tests for the GlobalPipelines Docker build context."""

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