"""Tests for the fail-closed custody-confirmation connector.

Verifies the anti-fabrication contract: no configuration => raises (never a
silent 'unregistered'); a genuine CSD positive => a guard-shaped confirmation; a
404 / registered=false / missing reference => None (never a false positive). The
output feeds KORE_CUSTODY_CONFIRMATIONS so guarded generators run only against
attested data.

Pure, deterministic, offline (HTTP is stubbed).
"""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "korenet_infrastructure")
)

from banking_rails.custody_confirmation_connector import (  # noqa: E402
    CustodyConfirmationConnector,
    CustodyConfirmationError,
    build_custody_confirmations,
)


class _StubConnector(CustodyConfirmationConnector):
    """Connector with a scripted HTTP layer and pre-set config/credential."""

    def __init__(self, system="CLEARSTREAM", response=None, http_error=None):
        super().__init__(
            system,
            base_url="https://csd.example/api",
            api_key="test-token",
        )
        self._response = response
        self._http_error = http_error

    def _http_get_json(self, url, headers):  # noqa: D401
        if self._http_error is not None:
            raise self._http_error
        return self._response


# ------------------------------------------------------------------ fail-closed
def test_unknown_system_refused():
    with pytest.raises(CustodyConfirmationError):
        CustodyConfirmationConnector("NASDAQ")


def test_no_base_url_raises(monkeypatch):
    monkeypatch.delenv("CLEARSTREAM_CUSTODY_API_BASE_URL", raising=False)
    conn = CustodyConfirmationConnector("CLEARSTREAM", api_key="x")
    with pytest.raises(CustodyConfirmationError):
        conn.fetch_confirmation("XS1234567890")


def test_no_credentials_raises(monkeypatch):
    monkeypatch.delenv("KEY_VAULT_NAME", raising=False)
    monkeypatch.delenv("CLEARSTREAM_CUSTODY_APIKEY_SECRET", raising=False)
    conn = CustodyConfirmationConnector(
        "CLEARSTREAM", base_url="https://csd.example/api"
    )
    with pytest.raises(CustodyConfirmationError):
        conn.fetch_confirmation("XS1234567890")


def test_empty_isin_raises():
    conn = _StubConnector(response={"reference": "x"})
    with pytest.raises(CustodyConfirmationError):
        conn.fetch_confirmation("  ")


# ------------------------------------------------------------------- positive
def test_genuine_positive_returns_guard_entry():
    conn = _StubConnector(
        response={
            "registered": True,
            "reference": "CBL-REG-2026-0099887",
            "confirmedAtUtc": "2026-07-20T10:00:00Z",
        }
    )
    entry = conn.to_guard_entry("XS1234567890")
    assert entry == {
        "reference": "CBL-REG-2026-0099887",
        "source": "CLEARSTREAM custody API @ https://csd.example/api",
        "confirmedAtUtc": "2026-07-20T10:00:00Z",
    }


def test_full_confirmation_includes_metadata():
    conn = _StubConnector(response={"registered": True, "reference": "R1"})
    conf = conn.fetch_confirmation("XS0000000001")
    assert conf["isin"] == "XS0000000001"
    assert conf["system"] == "CLEARSTREAM"
    assert conf["reference"] == "R1"


# ---------------------------------------------------------- negative -> None
def test_not_found_returns_none():
    conn = _StubConnector(response=None)  # simulates 404 handled in _http_get_json
    assert conn.fetch_confirmation("XS9999999999") is None


def test_registered_false_returns_none():
    conn = _StubConnector(response={"registered": False, "reference": "SHOULD-IGNORE"})
    assert conn.fetch_confirmation("XS1234567890") is None


def test_missing_reference_returns_none():
    conn = _StubConnector(response={"registered": True})
    assert conn.fetch_confirmation("XS1234567890") is None


def test_transport_error_fails_closed():
    conn = _StubConnector(http_error=CustodyConfirmationError("boom"))
    with pytest.raises(CustodyConfirmationError):
        conn.fetch_confirmation("XS1234567890")


# ------------------------------------------------- build_custody_confirmations
def test_build_only_includes_confirmed():
    def factory(system):
        # Confirm one ISIN, reject the other.
        def _resp_conn(sys_):
            return sys_

        conn_map = {
            "XS-CONFIRMED": {"registered": True, "reference": "OK-1"},
            "XS-UNREG": {"registered": False},
        }

        class _F(CustodyConfirmationConnector):
            def __init__(self):
                super().__init__(
                    system, base_url="https://csd.example/api", api_key="t"
                )

            def _http_get_json(self, url, headers):
                for isin, resp in conn_map.items():
                    if isin in url:
                        return resp
                return None

        return _F()

    out = build_custody_confirmations(
        {
            "CLEARSTREAM:XS-CONFIRMED": "XS-CONFIRMED",
            "CLEARSTREAM:XS-UNREG": "XS-UNREG",
        },
        connector_factory=factory,
    )
    assert "CLEARSTREAM:XS-CONFIRMED" in out
    assert "CLEARSTREAM:XS-UNREG" not in out
    assert out["CLEARSTREAM:XS-CONFIRMED"]["reference"] == "OK-1"


def test_build_propagates_failclosed_errors():
    def factory(system):
        class _F(CustodyConfirmationConnector):
            def __init__(self):
                super().__init__(system, base_url="", api_key="t")  # no URL -> raises

        return _F()

    with pytest.raises(CustodyConfirmationError):
        build_custody_confirmations(
            {"CLEARSTREAM:XS1": "XS1"}, connector_factory=factory
        )


# ------------------------------------------------------------------------- CLI
from banking_rails import custody_confirmations_cli as cli  # noqa: E402


def test_cli_load_requests_object(tmp_path):
    p = tmp_path / "req.json"
    p.write_text('{"CLEARSTREAM:XS1": "XS1"}', encoding="utf-8")
    assert cli._load_requests(str(p)) == {"CLEARSTREAM:XS1": "XS1"}


def test_cli_load_requests_array(tmp_path):
    p = tmp_path / "req.json"
    p.write_text('[{"system": "clearstream", "isin": "XS9"}]', encoding="utf-8")
    assert cli._load_requests(str(p)) == {"CLEARSTREAM:XS9": "XS9"}


def test_cli_writes_only_confirmed(tmp_path, monkeypatch):
    req = tmp_path / "req.json"
    req.write_text(
        '{"CLEARSTREAM:XS-OK": "XS-OK", "CLEARSTREAM:XS-NO": "XS-NO"}',
        encoding="utf-8",
    )
    out = tmp_path / "conf.json"

    def _fake_build(requests, connector_factory=None):
        return {
            "CLEARSTREAM:XS-OK": {
                "reference": "R-OK",
                "source": "CLEARSTREAM custody API @ https://csd.example/api",
                "confirmedAtUtc": "2026-07-23T00:00:00Z",
            }
        }

    monkeypatch.setattr(cli, "build_custody_confirmations", _fake_build)
    rc = cli.main(["--requests", str(req), "--out", str(out)])
    assert rc == 0
    written = json.loads(out.read_text(encoding="utf-8"))
    assert list(written.keys()) == ["CLEARSTREAM:XS-OK"]


def test_cli_failclosed_writes_nothing(tmp_path, monkeypatch):
    req = tmp_path / "req.json"
    req.write_text('{"CLEARSTREAM:XS1": "XS1"}', encoding="utf-8")
    out = tmp_path / "conf.json"

    def _boom(requests, connector_factory=None):
        raise CustodyConfirmationError("no endpoint configured")

    monkeypatch.setattr(cli, "build_custody_confirmations", _boom)
    rc = cli.main(["--requests", str(req), "--out", str(out)])
    assert rc == 1
    assert not out.exists()  # fail-closed: no partial file written
