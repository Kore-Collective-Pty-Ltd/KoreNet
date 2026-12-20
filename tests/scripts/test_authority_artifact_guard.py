"""Tests for the fail-closed authority-artifact guard (G-P0-018).

The guard must refuse every authority claim unless a verifiable
issuer-side confirmation (reference + non-self source) is supplied via
the environment. Self-sourced confirmations are the defect being stopped.
"""

from __future__ import annotations

import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

from authority_artifact_guard import (  # noqa: E402
    AuthorityArtifactUnverifiedError,
    missing_confirmations,
    require_authority_confirmations,
)

_ENV = ["KORE_AUTHORITY_CONFIRMATIONS", "KORE_AUTHORITY_CONFIRMATIONS_FILE"]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in _ENV:
        monkeypatch.delenv(k, raising=False)
    yield


def _confirm(**overrides):
    entry = {"reference": "issuer-register/12345", "source": "Mastercard Membership Services"}
    entry.update(overrides)
    return entry


def test_fail_closed_when_nothing_configured():
    with pytest.raises(AuthorityArtifactUnverifiedError):
        require_authority_confirmations(["card-network-license:MASTERCARD"])
    assert missing_confirmations(["card-network-license:MASTERCARD"]) == [
        "card-network-license:MASTERCARD"
    ]


def test_valid_confirmation_passes(monkeypatch):
    monkeypatch.setenv(
        "KORE_AUTHORITY_CONFIRMATIONS",
        json.dumps({"card-network-license:MASTERCARD": _confirm()}),
    )
    require_authority_confirmations(["card-network-license:MASTERCARD"])
    assert missing_confirmations(["card-network-license:MASTERCARD"]) == []


def test_missing_reference_fails_closed(monkeypatch):
    monkeypatch.setenv(
        "KORE_AUTHORITY_CONFIRMATIONS",
        json.dumps({"ap-number:KORENET": _confirm(reference="  ")}),
    )
    assert missing_confirmations(["ap-number:KORENET"]) == ["ap-number:KORENET"]


def test_self_sourced_confirmation_rejected(monkeypatch):
    monkeypatch.setenv(
        "KORE_AUTHORITY_CONFIRMATIONS",
        json.dumps(
            {"swift-bic:KORENET": _confirm(source="KoreNet Sovereign Registry")}
        ),
    )
    assert missing_confirmations(["swift-bic:KORENET"]) == ["swift-bic:KORENET"]


def test_partial_coverage_reports_only_missing(monkeypatch):
    monkeypatch.setenv(
        "KORE_AUTHORITY_CONFIRMATIONS",
        json.dumps(
            {
                "card-network-license:MASTERCARD": _confirm(),
                "card-network-license:VISA": _confirm(reference=""),
            }
        ),
    )
    missing = missing_confirmations(
        ["card-network-license:MASTERCARD", "card-network-license:VISA"]
    )
    assert missing == ["card-network-license:VISA"]


def test_file_based_confirmations(monkeypatch, tmp_path):
    conf = tmp_path / "confirmations.json"
    conf.write_text(
        json.dumps({"regulatory-license:fca": _confirm(source="FCA Register")})
    )
    monkeypatch.setenv("KORE_AUTHORITY_CONFIRMATIONS_FILE", str(conf))
    require_authority_confirmations(["regulatory-license:fca"])


def test_malformed_env_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_AUTHORITY_CONFIRMATIONS", "{not json")
    assert missing_confirmations(["ap-number:KORENET"]) == ["ap-number:KORENET"]


def test_license_generator_refuses_without_confirmations():
    """issue_card_issuing_licenses must fail closed before writing artifacts."""
    sys.path.insert(0, REPO_ROOT)
    import issue_card_issuing_licenses as gen

    with pytest.raises(Exception) as excinfo:
        gen.generate_issuing_licenses()
    assert "authority artifact" in str(excinfo.value).lower() or "confirmation" in str(
        excinfo.value
    ).lower()


def test_ap_bic_service_refuses_without_confirmations():
    """InfrastructureCredentialService.issue_all_credentials must fail closed."""
    sys.path.insert(0, REPO_ROOT)
    import issue_ap_numbers_and_swift_bic as apb

    service = apb.InfrastructureCredentialService()
    try:
        with pytest.raises(Exception) as excinfo:
            service.issue_all_credentials()
        assert "confirmation" in str(excinfo.value).lower() or "authority" in str(
            excinfo.value
        ).lower()
    finally:
        # the service mkdirs an output dir on construction; clean it up
        import shutil

        shutil.rmtree(service.output_dir, ignore_errors=True)
