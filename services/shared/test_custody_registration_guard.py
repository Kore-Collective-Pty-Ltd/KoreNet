"""Tests for the fail-closed custody-registration guard."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from custody_registration_guard import (  # noqa: E402
    CustodyRegistrationUnverifiedError,
    is_custody_registration_verified,
    require_verified_custody_registration,
)

_ENV = ["KORE_CUSTODY_CONFIRMATIONS", "KORE_CUSTODY_CONFIRMATIONS_FILE"]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in _ENV:
        monkeypatch.delenv(k, raising=False)
    yield


def test_fail_closed_when_nothing_configured():
    with pytest.raises(CustodyRegistrationUnverifiedError):
        require_verified_custody_registration("euroclear", "INST-1")
    assert is_custody_registration_verified("euroclear", "INST-1") is False


def test_valid_confirmation_passes(monkeypatch):
    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps(
            {
                "EUROCLEAR:INST-1": {
                    "reference": "EUR-CONF-99",
                    "source": "Euroclear Bank",
                }
            }
        ),
    )
    conf = require_verified_custody_registration("euroclear", "INST-1")
    assert conf["reference"] == "EUR-CONF-99"
    assert is_custody_registration_verified("EUROCLEAR", "INST-1") is True


def test_case_insensitive_system():
    # system normalises to upper; still fail-closed without config
    with pytest.raises(CustodyRegistrationUnverifiedError):
        require_verified_custody_registration("Clearstream", "X")


def test_missing_reference_or_source_is_rejected(monkeypatch):
    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps(
            {
                "DTC:A": {"reference": "", "source": "x"},
                "DTC:B": {"reference": "r"},  # no source
                "DTC:C": {"source": "s"},  # no reference
            }
        ),
    )
    for inst in ("A", "B", "C"):
        with pytest.raises(CustodyRegistrationUnverifiedError):
            require_verified_custody_registration("dtc", inst)


def test_unknown_system_raises():
    with pytest.raises(CustodyRegistrationUnverifiedError):
        require_verified_custody_registration("kore-internal-registry", "INST-1")


def test_empty_instrument_raises(monkeypatch):
    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps({"EUROCLEAR:": {"reference": "r", "source": "s"}}),
    )
    with pytest.raises(CustodyRegistrationUnverifiedError):
        require_verified_custody_registration("euroclear", "")


def test_file_based_confirmation(tmp_path, monkeypatch):
    p = tmp_path / "conf.json"
    p.write_text(
        json.dumps(
            {"CLEARSTREAM:INST-9": {"reference": "CED-7", "source": "Clearstream"}}
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS_FILE", str(p))
    conf = require_verified_custody_registration("clearstream", "INST-9")
    assert conf["source"] == "Clearstream"


def test_malformed_json_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{not valid json")
    with pytest.raises(CustodyRegistrationUnverifiedError):
        require_verified_custody_registration("dtc", "INST-1")
