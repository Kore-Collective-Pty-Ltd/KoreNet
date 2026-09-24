from __future__ import annotations

from Scripts.validate_self_hosted_runners import _classify, scan


def test_no_unexempted_hosted_runners() -> None:
    """Every workflow job must declare an explicit runner, and any self-hosted
    retention must be sanctioned in the exemptions file. No parse errors are
    tolerated."""
    violations, _exempted, parse_errors = scan()
    assert not parse_errors, f"workflow parse errors: {parse_errors}"
    assert not violations, f"unsanctioned runner declarations: {violations}"


def test_classify_detects_hosted_and_self_hosted() -> None:
    # Owner decision 2026-09-22 inverted the posture to github-hosted-default,
    # so these expectations are the mirror of what they were.
    assert _classify("ubuntu-latest")[0] is True
    assert _classify("windows-2022")[0] is True
    assert _classify("macos-latest")[0] is True
    # Self-hosted is now the deviation; `scan` routes it through the exemptions.
    assert _classify("self-hosted")[0] is False
    assert _classify(["self-hosted", "linux"])[0] is False
    # A runner nobody can resolve statically is non-compliant under either posture.
    assert _classify("${{ matrix.os }}")[0] is False
