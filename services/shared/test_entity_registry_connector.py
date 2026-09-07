"""Tests for the GLEIF entity registry connector.

Fixtures are LEIs actually present in this repository's metadata files, and the
transport is stubbed from real GLEIF responses captured 2026-09-06, so the suite
is deterministic and makes no network call.
"""

from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import entity_registry_connector as connector  # noqa: E402
from entity_registry_connector import (  # noqa: E402
    EntityLookupUnavailableError,
    has_valid_lei_checksum,
    lookup_lei,
)

# From JPM_200M_USD_NCD_Custodial_Receipt / Deutsche / BofA / ABN AMRO metadata.
JPM_LEI = "7H6GLXDRUGQFU57RNE97"
DEUTSCHE_LEI = "7LTWFZYICNSX8D621K86"
BOFA_LEI = "9DJT3UXIJIZJI4WXO774"
ABN_LEI = "BFXS5XCH7N0Y05NIXW11"
# From absa_kenya_38m_usd_ncd/absa_kenya_ncd_record.json
FABRICATED_LEI = "KORECOLLECTIVE001LEI"

_GLEIF_OK = {
    "data": {
        "attributes": {
            "entity": {
                "legalName": {"name": "JPMorgan Chase Bank, National Association"},
                "legalAddress": {"country": "US"},
            },
            "registration": {"status": "ISSUED"},
        }
    }
}


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for key in ("KORE_ENTITY_REGISTRY_URL", "KORE_ENTITY_REGISTRY_TIMEOUT_S"):
        monkeypatch.delenv(key, raising=False)


class _Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _stub(monkeypatch, payload):
    monkeypatch.setattr(
        connector.urllib.request,
        "urlopen",
        lambda request, timeout=None: _Response(json.dumps(payload).encode()),
    )


def _raise(monkeypatch, exc):
    def fake_urlopen(request, timeout=None):
        raise exc

    monkeypatch.setattr(connector.urllib.request, "urlopen", fake_urlopen)


# -- checksum, before any network call --------------------------------------


@pytest.mark.parametrize("lei", [JPM_LEI, DEUTSCHE_LEI, BOFA_LEI, ABN_LEI])
def test_real_bank_leis_pass_the_checksum(lei):
    assert has_valid_lei_checksum(lei)


def test_the_fabricated_lei_fails_the_checksum():
    assert not has_valid_lei_checksum(FABRICATED_LEI)


@pytest.mark.parametrize(
    "bad", ["", "   ", "TOOSHORT", JPM_LEI + "X", "7H6GLXDRUGQFU57RNE9!"]
)
def test_malformed_leis_fail_the_checksum(bad):
    assert not has_valid_lei_checksum(bad)


def test_malformed_lei_makes_no_network_call(monkeypatch):
    def explode(*_a, **_k):
        raise AssertionError("a malformed LEI must not reach GLEIF")

    monkeypatch.setattr(connector.urllib.request, "urlopen", explode)
    result = lookup_lei(FABRICATED_LEI)
    assert not result.found
    assert "checksum" in (result.detail or "")


def test_a_valid_checksum_is_not_issuance(monkeypatch):
    """Arithmetic passes; only GLEIF decides whether it was issued."""
    assert has_valid_lei_checksum(JPM_LEI)
    _raise(monkeypatch, urllib.error.HTTPError("u", 404, "Not Found", {}, None))
    assert not lookup_lei(JPM_LEI).issued


# -- lookup -----------------------------------------------------------------


def test_issued_record_is_reported(monkeypatch):
    _stub(monkeypatch, _GLEIF_OK)
    result = lookup_lei(JPM_LEI)
    assert result.found and result.issued
    assert result.legal_name == "JPMorgan Chase Bank, National Association"
    assert result.country == "US"
    assert result.registration_status == "ISSUED"


def test_a_404_is_a_real_answer_not_an_outage(monkeypatch):
    """GLEIF is complete for LEIs, so absence is meaningful here."""
    _raise(monkeypatch, urllib.error.HTTPError("u", 404, "Not Found", {}, None))
    result = lookup_lei(JPM_LEI)
    assert not result.found
    assert result.detail == "no GLEIF record"


def test_a_lapsed_registration_is_found_but_not_issued(monkeypatch):
    payload = json.loads(json.dumps(_GLEIF_OK))
    payload["data"]["attributes"]["registration"]["status"] = "LAPSED"
    _stub(monkeypatch, payload)
    result = lookup_lei(JPM_LEI)
    assert result.found
    assert not result.issued


def test_result_serialises(monkeypatch):
    _stub(monkeypatch, _GLEIF_OK)
    payload = lookup_lei(JPM_LEI).as_dict()
    assert payload["issued"] is True
    assert payload["source"] == "gleif"


# -- unreachable is never a verdict -----------------------------------------


@pytest.mark.parametrize(
    "exc",
    [urllib.error.URLError("dns"), TimeoutError("timed out"), OSError("reset")],
)
def test_transport_failure_raises(monkeypatch, exc):
    _raise(monkeypatch, exc)
    with pytest.raises(EntityLookupUnavailableError, match="unreachable"):
        lookup_lei(JPM_LEI)


@pytest.mark.parametrize("code", [429, 500, 503])
def test_non_404_http_errors_raise(monkeypatch, code):
    _raise(monkeypatch, urllib.error.HTTPError("u", code, "err", {}, None))
    with pytest.raises(EntityLookupUnavailableError, match=str(code)):
        lookup_lei(JPM_LEI)


def test_unparseable_body_raises(monkeypatch):
    monkeypatch.setattr(
        connector.urllib.request,
        "urlopen",
        lambda request, timeout=None: _Response(b"{not json"),
    )
    with pytest.raises(EntityLookupUnavailableError, match="unparseable"):
        lookup_lei(JPM_LEI)


@pytest.mark.parametrize("payload", [{}, {"data": None}, {"data": []}, []])
def test_unexpected_shape_raises(monkeypatch, payload):
    _stub(monkeypatch, payload)
    with pytest.raises(EntityLookupUnavailableError, match="unexpected shape"):
        lookup_lei(JPM_LEI)


def test_empty_lei_raises():
    with pytest.raises(ValueError, match="lei is required"):
        lookup_lei("   ")


def test_connector_never_generates_an_identifier():
    source = Path(connector.__file__).read_text(encoding="utf-8")
    for forbidden in ("uuid", "random", "secrets"):
        assert (
            forbidden not in source
        ), f"connector must not mint identifiers ({forbidden})"
