from __future__ import annotations

from Scripts.validate_self_hosted_runners import _classify, scan


def test_no_unexempted_hosted_runners() -> None:
    """Every workflow job must be self-hosted unless sanctioned in the
    exemptions file. No parse errors are tolerated."""
    violations, _exempted, parse_errors = scan()
    assert not parse_errors, f"workflow parse errors: {parse_errors}"
    assert not violations, f"non-exempt GitHub-hosted runners: {violations}"


def test_classify_detects_hosted_and_self_hosted() -> None:
    # GitHub-hosted labels are non-compliant.
    assert _classify("ubuntu-latest")[0] is False
    assert _classify("windows-2022")[0] is False
    assert _classify("macos-latest")[0] is False
    # Self-hosted (string and list forms) is compliant.
    assert _classify("self-hosted")[0] is True
    assert _classify(["self-hosted", "linux"])[0] is True
    # An expression that does not pin self-hosted is treated as non-compliant.
    assert _classify("${{ matrix.os }}")[0] is False
