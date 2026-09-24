"""Unit tests for KoreOracleClient (PR-8) — TWAP + MAD outlier rejection."""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any, Dict, List

import pytest

from korenet_infrastructure.bridges.kore_oracle_client import (
    KoreOracleClient,
    KoreOracleError,
)


class _FakeTransport:
    """Stub HTTP transport — returns a pre-canned JSON payload."""

    def __init__(self, payload: Dict[str, Any], *, raise_on_get: Exception = None):
        self.payload = payload
        self.raise_on_get = raise_on_get
        self.last_url: str = ""
        self.last_headers: Dict[str, str] = {}

    def get(self, url: str, *, headers: Dict[str, str], timeout_s: float) -> str:
        self.last_url = url
        self.last_headers = headers
        if self.raise_on_get is not None:
            raise self.raise_on_get
        return json.dumps(self.payload)


def _samples(
    *,
    base_ts: int = 1_713_100_000,
    count: int = 10,
    price: Decimal = Decimal("3100.00"),
    outliers: int = 0,
) -> List[Dict[str, Any]]:
    out = []
    for i in range(count):
        p = price + Decimal(i) * Decimal("1.25")
        out.append(
            {
                "timestamp": base_ts + i,
                "price": str(p),
                "source": "coinbase",
            }
        )
    # Inject outliers at the tail.
    for i in range(outliers):
        out.append(
            {
                "timestamp": base_ts + count + i,
                "price": str(price * Decimal("10")),
                "source": "anomalous-source",
            }
        )
    return out


def _client_with(
    payload: Dict[str, Any], **overrides: Any
) -> tuple[KoreOracleClient, _FakeTransport]:
    config = {
        "endpoint": "https://oracle.korenet.cloud",
        "api_key": "unit-test-token",
        "timeout_s": 2.0,
        "window": 20,
        "min_samples": 5,
        "max_staleness_s": 3600 * 24 * 365,
        "mad_z": 3.5,
    }
    config.update(overrides)
    transport = _FakeTransport(payload)
    client = KoreOracleClient(transport=transport, **config)
    return client, transport


def test_oracle_happy_path_returns_twap() -> None:
    payload = {"pair": "ETH/USD", "samples": _samples(count=10)}
    client, transport = _client_with(payload, max_staleness_s=10_000_000_000)
    quote = client.get_rate("ETH/USD", now=1_713_100_020)
    assert quote.pair == "ETH/USD"
    assert quote.samples_considered == 10
    assert quote.samples_kept == 10
    assert quote.rate > Decimal("0")
    assert "Bearer unit-test-token" in transport.last_headers["Authorization"]
    assert (
        "pair=ETH%2FUSD" in transport.last_url or "pair=ETH/USD" in transport.last_url
    )


def test_oracle_mad_filters_outliers() -> None:
    payload = {"pair": "ETH/USD", "samples": _samples(count=10, outliers=3)}
    client, _ = _client_with(payload, max_staleness_s=10_000_000_000)
    quote = client.get_rate("ETH/USD", now=1_713_100_050)
    assert quote.samples_considered == 13
    assert quote.samples_kept == 10
    assert quote.mad > Decimal("0")


def test_oracle_fails_closed_when_too_few_samples_after_mad() -> None:
    # Exactly min_samples=5 before outliers; outliers strip 3 leaving 5 — OK.
    # Reduce to 4 by requiring min_samples=8 so we fail.
    payload = {"pair": "ETH/USD", "samples": _samples(count=5, outliers=3)}
    client, _ = _client_with(payload, min_samples=8, max_staleness_s=10_000_000_000)
    with pytest.raises(KoreOracleError, match="samples after MAD-filter|samples"):
        client.get_rate("ETH/USD", now=1_713_100_050)


def test_oracle_fails_closed_on_stale_data() -> None:
    payload = {"pair": "ETH/USD", "samples": _samples(count=10, base_ts=1000)}
    client, _ = _client_with(payload, max_staleness_s=60)
    with pytest.raises(KoreOracleError, match="freshest sample"):
        client.get_rate("ETH/USD", now=9_999_999_999)


def test_oracle_fails_closed_on_malformed_payload() -> None:
    client, _ = _client_with({"pair": "ETH/USD"})  # no samples key
    with pytest.raises(KoreOracleError):
        client.get_rate("ETH/USD", now=1_713_100_020)


def test_oracle_fails_closed_on_transport_error() -> None:
    transport = _FakeTransport({}, raise_on_get=ConnectionError("socket closed"))
    client = KoreOracleClient(
        endpoint="https://oracle.korenet.cloud",
        api_key="x",
        transport=transport,
    )
    with pytest.raises(KoreOracleError, match="HTTP GET|socket closed"):
        client.get_rate("ETH/USD", now=1_713_100_020)


def test_oracle_fails_closed_on_non_positive_price() -> None:
    payload = {
        "pair": "ETH/USD",
        "samples": [
            {"timestamp": 1, "price": "0", "source": "x"},
            {"timestamp": 2, "price": "-1", "source": "x"},
        ]
        + _samples(count=10, base_ts=3),
    }
    client, _ = _client_with(payload, max_staleness_s=10_000_000_000)
    with pytest.raises(KoreOracleError, match="non-positive price"):
        client.get_rate("ETH/USD", now=1_713_100_020)


def test_oracle_requires_endpoint_and_api_key() -> None:
    import os as _os

    _save_ep = _os.environ.pop("KORE_ORACLE_ENDPOINT", None)
    _save_ak = _os.environ.pop("KORE_ORACLE_API_KEY", None)
    try:
        with pytest.raises(KoreOracleError, match="KORE_ORACLE_ENDPOINT"):
            KoreOracleClient(endpoint="", api_key="x")
        with pytest.raises(KoreOracleError, match="KORE_ORACLE_API_KEY"):
            KoreOracleClient(endpoint="https://oracle.korenet.cloud", api_key="")
    finally:
        if _save_ep is not None:
            _os.environ["KORE_ORACLE_ENDPOINT"] = _save_ep
        if _save_ak is not None:
            _os.environ["KORE_ORACLE_API_KEY"] = _save_ak
