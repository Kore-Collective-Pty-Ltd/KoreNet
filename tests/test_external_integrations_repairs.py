"""Wave 1 stub-repair tests for external integration providers.

Verifies the two genuine fake-data/stub paths flagged by the audit are repaired:
- crypto_exchanges: unsupported exchange no longer emits fake zero rates.
- payment_processor_diagnostics: non-stripe processors get a real generic
  diagnostic (sealed) instead of a "not implemented" stub.
"""

from __future__ import annotations

import asyncio
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def external_services_namespace(monkeypatch):
    package = types.ModuleType("services")
    package.__path__ = [str(Path(__file__).resolve().parents[1] / "services")]
    monkeypatch.setitem(sys.modules, "services", package)


def test_unsupported_exchange_is_fail_closed_not_fake_zeros():
    from services.external_integrations.providers.crypto_exchanges import (
        CryptoExchangeManager,
    )

    manager = CryptoExchangeManager(None)
    result = asyncio.run(manager.get_exchange_rates("mystery", ["BTC/USD"]))
    assert result["success"] is False
    assert result["exchange"] == "mystery"
    assert "not integrated" in result["error"]
    # No fabricated numeric prices may be present.
    assert "last" not in result and "bid" not in result and "ask" not in result
    assert not result.get("rates")
    assert "not implemented" not in str(result).lower()


def test_supported_exchange_preserves_provider_quote():
    from services.external_integrations.providers.crypto_exchanges import (
        CryptoExchangeManager,
    )

    class Response:
        status = 200

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def json(self):
            return {"bid": "49999", "ask": "50001", "price": "50000", "volume": "2"}

    requests = []

    class Session:
        def get(self, url):
            requests.append(url)
            return Response()

    manager = CryptoExchangeManager(None)
    manager.sessions["coinbase"] = Session()
    result = asyncio.run(manager.get_exchange_rates("coinbase", ["BTC/USD"]))
    assert result["success"] is True
    quote = result["rates"]["BTC/USD"]
    assert {key: quote[key] for key in ("bid", "ask", "last", "volume")} == {
        "bid": 49999.0, "ask": 50001.0, "last": 50000.0, "volume": 2.0,
    }
    assert requests == ["https://api.pro.coinbase.com/products/BTC-USD/ticker"]


def test_generic_processor_diagnostic_is_real_not_stub(monkeypatch):
    from services.external_integrations.diagnostics.payment_processor_diagnostics import (
        PaymentProcessorDiagnostics,
    )

    monkeypatch.delenv("PAYPAL_API_KEY", raising=False)
    monkeypatch.delenv("PAYPAL_SECRET_KEY", raising=False)
    diag = PaymentProcessorDiagnostics()
    res = asyncio.run(diag._run_generic_diagnostic("paypal"))
    assert res["diagnostic"] == "generic"
    assert "not implemented" not in str(res).lower()
    assert res["checks"]["registered"] is False
    assert res["checks"]["credentials_present"] is False
    assert res["success"] is False
    assert "__seal__" in res  # Omega777/GODMODE/eternal sovereign seal applied


def test_generic_processor_diagnostic_detects_credentials(monkeypatch):
    from services.external_integrations.diagnostics.payment_processor_diagnostics import (
        PaymentProcessorDiagnostics,
    )

    monkeypatch.setenv("PAYPAL_API_KEY", "real-key")
    diag = PaymentProcessorDiagnostics()
    res = asyncio.run(diag._run_generic_diagnostic("paypal"))
    assert res["checks"]["credentials_present"] is True
