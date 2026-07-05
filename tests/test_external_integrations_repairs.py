"""Wave 1 stub-repair tests for external integration providers.

Verifies the two genuine fake-data/stub paths flagged by the audit are repaired:
- crypto_exchanges: unsupported exchange no longer emits fake zero rates.
- payment_processor_diagnostics: non-stripe processors get a real generic
  diagnostic (sealed) instead of a "not implemented" stub.
"""

from __future__ import annotations

import asyncio


def test_unsupported_exchange_is_fail_closed_not_fake_zeros():
    from services.external_integrations.providers.crypto_exchanges import (
        CryptoExchangeManager,
    )

    rates = CryptoExchangeManager._unsupported_exchange_rates("mystery", ["BTC/USD"])
    entry = rates["BTC/USD"]
    assert entry["available"] is False
    assert entry["error"] == "unsupported_exchange"
    # No fabricated numeric prices may be present.
    assert "last" not in entry and "bid" not in entry and "ask" not in entry
    assert "not implemented" not in str(entry).lower()
    assert CryptoExchangeManager._has_live_rate(rates) is False


def test_has_live_rate_true_for_real_quote():
    from services.external_integrations.providers.crypto_exchanges import (
        CryptoExchangeManager,
    )

    assert CryptoExchangeManager._has_live_rate({"BTC/USD": {"last": 50000.0}}) is True
    assert (
        CryptoExchangeManager._has_live_rate(
            {"BTC/USD": {"available": False, "error": "unsupported_exchange"}}
        )
        is False
    )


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
