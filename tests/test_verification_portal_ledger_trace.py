"""Wave 2 tests: verification-portal ledger trace is wired to the REAL ledger.

Verifies the formerly-fabricated `/api/trace/ledger` data is gone: the source
now queries the canonical KoreLedger API and is fail-closed (no invented
amounts, block heights or tx hashes). `http_get` is injected with a stub
response (test infrastructure only; production uses requests.get).
"""

from __future__ import annotations

import os
import sys

import pytest

_PORTAL = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "services", "verification-portal"
)
if _PORTAL not in sys.path:
    sys.path.insert(0, _PORTAL)

from ledger_trace_source import (  # noqa: E402
    LedgerEntriesNotFound,
    LedgerSourceUnavailable,
    build_ledger_trace,
    fetch_ledger_entries,
)


class _Resp:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_fail_closed_when_no_api_url():
    with pytest.raises(LedgerSourceUnavailable):
        fetch_ledger_entries(None, "REF1", http_get=lambda *a, **k: _Resp(200, {}))


def test_fail_closed_when_unreachable():
    def boom(*a, **k):
        raise OSError("connection refused")

    with pytest.raises(LedgerSourceUnavailable):
        fetch_ledger_entries("https://api.korenet.cloud", "REF1", http_get=boom)


def test_fail_closed_on_unauthorized():
    with pytest.raises(LedgerSourceUnavailable):
        fetch_ledger_entries(
            "https://api.korenet.cloud", "REF1", http_get=lambda *a, **k: _Resp(401)
        )


def test_not_found_when_no_real_entries():
    with pytest.raises(LedgerEntriesNotFound):
        build_ledger_trace(
            "REF1",
            ["L1"],
            base="https://api.korenet.cloud",
            http_get=lambda *a, **k: _Resp(200, {"entries": []}),
        )


def test_returns_real_entries_only_no_fabrication():
    real = {
        "entries": [
            {
                "entryId": "GL-REF1-REAL",
                "accountId": "1100-SETTLEMENTS",
                "amount": 1234.56,
                "currency": "USD",
                "direction": "DEBIT",
                "entryHash": "0xabc",
                "koreStatus": "ANCHORED",
            }
        ]
    }
    trace = build_ledger_trace(
        "REF1",
        ["L1", "L2", "L3"],
        base="https://api.korenet.cloud",
        http_get=lambda *a, **k: _Resp(200, real),
    )
    assert trace["success"] is True
    assert trace["authoritative"] is True
    assert trace["data_provenance"] == "korenet-ledger-api"
    # Exactly the real entries \x97 none of the old fabricated values.
    assert trace["ledger_entries"] == real["entries"]
    blob = str(trace)
    assert "850123" not in blob  # old fake block height
    assert "NOSTRO-CITIBANK-USD" not in blob  # old fake nostro account
    assert "0x" + "a" * 64 not in blob  # old fake tx hash
