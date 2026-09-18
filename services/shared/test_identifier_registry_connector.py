"""Tests for the identifier registry connector and its wiring into the guard.

The transport is stubbed so these are deterministic and make no network call.
Response shapes are copied from real OpenFIGI replies captured 2026-09-06:
``US0378331005`` returned 263 records for APPLE INC; ``CHASUS459`` returned
``{"warning": "No identifier found."}``.
"""

from __future__ import annotations

import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import identifier_provenance_guard as guard  # noqa: E402
import identifier_registry_connector as connector  # noqa: E402
from identifier_provenance_guard import (  # noqa: E402
    IdentifierAssignmentUnverifiedError,
    IdentifierProvenance,
)
from identifier_registry_connector import (  # noqa: E402
    RegistryLookupUnavailableError,
    lookup,
)

REAL_ISIN = "US0378331005"
MINTED_CUSIP = "CHASUS459"

_ENV = (
    "KORE_IDENTIFIER_ASSIGNMENTS",
    "KORE_IDENTIFIER_ASSIGNMENTS_FILE",
    "KORE_IDENTIFIER_REGISTRY_ENABLED",
    "KORE_OPENFIGI_API_KEY",
    "KORE_IDENTIFIER_REGISTRY_URL",
)


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for key in _ENV:
        monkeypatch.delenv(key, raising=False)


class _Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _stub(monkeypatch, payload, *, captured=None):
    def fake_urlopen(request, timeout=None):
        if captured is not None:
            captured.append(request)
        return _Response(json.dumps(payload).encode())

    monkeypatch.setattr(connector.urllib.request, "urlopen", fake_urlopen)


def _raise(monkeypatch, exc):
    def fake_urlopen(request, timeout=None):
        raise exc

    monkeypatch.setattr(connector.urllib.request, "urlopen", fake_urlopen)


# -- lookup -----------------------------------------------------------------


def test_match_is_reported_as_known(monkeypatch):
    _stub(monkeypatch, [{"data": [{"name": "APPLE INC"}] * 263}])
    result = lookup("ISIN", REAL_ISIN)
    assert result.known
    assert result.match_count == 263
    assert result.name == "APPLE INC"


def test_miss_is_reported_as_not_known(monkeypatch):
    _stub(monkeypatch, [{"warning": "No identifier found."}])
    result = lookup("CUSIP", MINTED_CUSIP)
    assert not result.known
    assert result.match_count == 0
    assert "No identifier found." in (result.detail or "")


def test_api_key_is_sent_when_configured(monkeypatch):
    captured: list = []
    monkeypatch.setenv("KORE_OPENFIGI_API_KEY", "test-key")
    _stub(monkeypatch, [{"warning": "No identifier found."}], captured=captured)
    lookup("ISIN", REAL_ISIN)
    assert captured[0].headers.get("X-openfigi-apikey") == "test-key"


def test_no_api_key_header_when_unset(monkeypatch):
    captured: list = []
    _stub(monkeypatch, [{"warning": "No identifier found."}], captured=captured)
    lookup("ISIN", REAL_ISIN)
    assert "X-openfigi-apikey" not in captured[0].headers


# -- unreachable is never a verdict -----------------------------------------


@pytest.mark.parametrize(
    "exc",
    [
        urllib.error.URLError("dns"),
        TimeoutError("timed out"),
        OSError("connection reset"),
    ],
)
def test_transport_failure_raises(monkeypatch, exc):
    _raise(monkeypatch, exc)
    with pytest.raises(RegistryLookupUnavailableError, match="unreachable"):
        lookup("ISIN", REAL_ISIN)


def test_http_error_raises(monkeypatch):
    _raise(monkeypatch, urllib.error.HTTPError("u", 429, "Too Many Requests", {}, None))
    with pytest.raises(RegistryLookupUnavailableError, match="HTTP 429"):
        lookup("ISIN", REAL_ISIN)


@pytest.mark.parametrize("payload", [[], {}, [None]])
def test_unexpected_shape_raises(monkeypatch, payload):
    _stub(monkeypatch, payload)
    with pytest.raises(RegistryLookupUnavailableError):
        lookup("ISIN", REAL_ISIN)


def test_unparseable_body_raises(monkeypatch):
    def fake_urlopen(request, timeout=None):
        return _Response(b"{not json")

    monkeypatch.setattr(connector.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(RegistryLookupUnavailableError, match="unparseable"):
        lookup("ISIN", REAL_ISIN)


def test_unsupported_kind_and_empty_value_raise():
    with pytest.raises(ValueError, match="unsupported identifier kind"):
        lookup("SEDOL", "0263494")
    with pytest.raises(ValueError, match="value is required"):
        lookup("ISIN", "   ")


# -- wiring into the guard --------------------------------------------------


def test_guard_makes_no_network_call_unless_enabled(monkeypatch):
    def explode(*_a, **_k):
        raise AssertionError("guard must not reach the network when disabled")

    monkeypatch.setattr(connector.urllib.request, "urlopen", explode)
    result = guard.classify_identifier("CUSIP", MINTED_CUSIP)
    assert result.provenance is IdentifierProvenance.INTERNAL_REFERENCE


def test_enabled_lookup_promotes_a_known_identifier(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_REGISTRY_ENABLED", "true")
    _stub(monkeypatch, [{"data": [{"name": "APPLE INC"}] * 263}])
    result = guard.classify_identifier("ISIN", REAL_ISIN)
    assert result.assigned
    assert result.note == "APPLE INC"


def test_enabled_lookup_leaves_a_miss_internal(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_REGISTRY_ENABLED", "true")
    _stub(monkeypatch, [{"warning": "No identifier found."}])
    result = guard.classify_identifier("CUSIP", MINTED_CUSIP)
    assert not result.assigned
    assert "not known to openfigi" in (result.note or "")


def test_enabled_lookup_still_raises_for_require(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_REGISTRY_ENABLED", "true")
    _stub(monkeypatch, [{"warning": "No identifier found."}])
    with pytest.raises(IdentifierAssignmentUnverifiedError):
        guard.require_agency_assigned_identifier("CUSIP", MINTED_CUSIP)


def test_an_outage_does_not_silently_pass_or_fail(monkeypatch):
    """An unreachable registry must surface, not resolve to a verdict."""
    monkeypatch.setenv("KORE_IDENTIFIER_REGISTRY_ENABLED", "true")
    _raise(monkeypatch, urllib.error.URLError("dns"))
    with pytest.raises(RegistryLookupUnavailableError):
        guard.classify_identifier("ISIN", REAL_ISIN)


def test_supplied_assignment_takes_precedence_over_lookup(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_REGISTRY_ENABLED", "true")
    monkeypatch.setenv(
        "KORE_IDENTIFIER_ASSIGNMENTS",
        json.dumps({f"CUSIP:{MINTED_CUSIP}": {"agency": "CGS", "reference": "R1"}}),
    )

    def explode(*_a, **_k):
        raise AssertionError("supplied evidence should short-circuit the lookup")

    monkeypatch.setattr(connector.urllib.request, "urlopen", explode)
    assert guard.require_agency_assigned_identifier("CUSIP", MINTED_CUSIP).assigned


def test_connector_never_generates_an_identifier():
    source = Path(connector.__file__).read_text(encoding="utf-8")
    for forbidden in ("uuid", "random", "secrets"):
        assert (
            forbidden not in source
        ), f"connector must not mint identifiers ({forbidden})"
