"""Regression cover for the NCD pack custody-certificate gate.

The portal's save/create path returned HTTP 500 "unknown external CSD
'DEPOSITORY'" because ``build_final_ncd_pack_pdfs`` called the fail-closed
custody guard with a document label instead of a CSD system name. These tests
pin the guard's contract so the same class of mistake fails in CI rather than in
the portal.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "services", "shared"
    ),
)

from custody_registration_guard import (  # noqa: E402
    CustodyRegistrationUnverifiedError,
    is_custody_registration_verified,
    require_verified_custody_registration,
)

INSTRUMENT = "XS1234567890"


@pytest.fixture(autouse=True)
def _clear_confirmations(monkeypatch):
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS", raising=False)
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)


def _confirm(monkeypatch, system, instrument, reference="CS-REF-1", source="ops"):
    import json

    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps(
            {f"{system}:{instrument}": {"reference": reference, "source": source}}
        ),
    )


def test_document_label_is_not_a_csd():
    """The original defect: 'DEPOSITORY' is a section title, not a CSD."""
    with pytest.raises(
        CustodyRegistrationUnverifiedError, match="unknown external CSD"
    ):
        require_verified_custody_registration("DEPOSITORY", INSTRUMENT)

    assert is_custody_registration_verified("DEPOSITORY", INSTRUMENT) is False


@pytest.mark.parametrize("system", ["EUROCLEAR", "CLEARSTREAM", "DTC", "DTCC"])
def test_real_csds_are_accepted_as_system_names(system):
    """Valid systems fail on the missing confirmation, not on the name."""
    with pytest.raises(CustodyRegistrationUnverifiedError) as excinfo:
        require_verified_custody_registration(system, INSTRUMENT)
    assert "unknown external CSD" not in str(excinfo.value)
    assert "NOT verified" in str(excinfo.value)


def test_unverified_is_false_not_raising():
    """The gating path uses the non-raising variant so a pack can still build."""
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False
    assert is_custody_registration_verified("EUROCLEAR", INSTRUMENT) is False


def test_verified_confirmation_unlocks_only_its_own_system(monkeypatch):
    _confirm(monkeypatch, "CLEARSTREAM", INSTRUMENT)
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is True
    assert is_custody_registration_verified("EUROCLEAR", INSTRUMENT) is False


def test_verified_confirmation_is_instrument_scoped(monkeypatch):
    _confirm(monkeypatch, "CLEARSTREAM", INSTRUMENT)
    assert is_custody_registration_verified("CLEARSTREAM", "XS9999999999") is False


@pytest.mark.parametrize(
    "entry",
    [
        {"reference": "", "source": "ops"},
        {"reference": "CS-REF-1", "source": ""},
        {"reference": "CS-REF-1"},
        {"source": "ops"},
        "not-a-dict",
    ],
)
def test_incomplete_confirmations_are_rejected(monkeypatch, entry):
    """A confirmation needs BOTH a reference and who confirmed it."""
    import json

    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps({f"CLEARSTREAM:{INSTRUMENT}": entry}),
    )
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False


def test_malformed_config_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{not json")
    assert is_custody_registration_verified("CLEARSTREAM", INSTRUMENT) is False
