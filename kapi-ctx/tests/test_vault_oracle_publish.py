"""Decimals scaling for vault oracle reports (no network access)."""

import importlib.util
import sys
import types
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]


def _load_vault_oracle_publish():
    # A bare `korenet_auth` import can resolve to a portal copy that lacks
    # KoreNetAuth; these tests never authenticate, so stub it while loading.
    stub = types.ModuleType("korenet_auth")
    stub.KoreNetAuth = object
    previous = sys.modules.get("korenet_auth")
    sys.modules["korenet_auth"] = stub
    try:
        spec = importlib.util.spec_from_file_location(
            "vault_oracle_publish_under_test", _ROOT / "vault_oracle_publish.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        if previous is None:
            sys.modules.pop("korenet_auth", None)
        else:
            sys.modules["korenet_auth"] = previous
    return module


vop = _load_vault_oracle_publish()


def _builder():
    builder = object.__new__(vop.VaultOracleReportBuilder)
    builder.fx_rates = {"USD": 1.0}
    builder.nonce_state = {}
    return builder


def _onchain(**overrides):
    base = {
        "eth_addr": "0x1169C36203d27FF1E58213974A5b9B3924CfD2f8",
        "kore_addr": "0x1169C36203d27FF1E58213974A5b9B3924CfD2f8",
        "kusdv2_eth": None,
        "kusdv2_eth_decimals": None,
        "kusdv2_kore": None,
        "kusdv2_kore_decimals": None,
        "ksov_kore": None,
        "ksov_kore_decimals": None,
        "eth_native_wei": 0,
        "kore_native_wei": 0,
    }
    base.update(overrides)
    return base


VAULT = {
    "vault_id": "kcsa",
    "vault_type": "KCSA_MASTER",
    "currency": "USD",
    "balance": 0,
}


def test_scale_to_usd6_exact():
    assert vop._scale_to_usd6(2_000 * 10**18, 18) == 2_000 * 10**6
    assert vop._scale_to_usd6(5_000_000, 6) == 5_000_000
    assert vop._scale_to_usd6(7, 2) == 70_000


def test_scale_to_usd6_refuses_precision_loss():
    with pytest.raises(ValueError):
        vop._scale_to_usd6(10**18 + 1, 18)


def test_18_decimal_korechain_balance_reports_2000_usd_not_quadrillions():
    report = _builder().build_report(
        VAULT, None, _onchain(kusdv2_kore=2 * 10**21, kusdv2_kore_decimals=18)
    )
    assert report["koreChainValueUsd6"] == 2_000 * 10**6
    assert report["kusdM1Liquidity"] == 2_000 * 10**6
    assert report["m1BackingUsd6"] == 2_000 * 10**6
    assert "__stale" not in report


def test_unreadable_decimals_marks_report_stale():
    report = _builder().build_report(
        VAULT, None, _onchain(kusdv2_kore=2 * 10**21, kusdv2_kore_decimals=None)
    )
    assert report["__stale"] is True
    assert any("decimals() unreadable" in e for e in report["errors"])
    assert report["onchainMeasured"]["korechain"] is False


def test_sub_usd6_dust_marks_report_stale():
    report = _builder().build_report(
        VAULT, None, _onchain(kusdv2_eth=10**18 + 1, kusdv2_eth_decimals=18)
    )
    assert report["__stale"] is True
    assert any("not exactly representable" in e for e in report["errors"])


def test_ksov_coin_amount_uses_token_decimals():
    report = _builder().build_report(
        VAULT, None, _onchain(ksov_kore=3 * 10**18, ksov_kore_decimals=18)
    )
    ksov = [c for c in report["coinContents"] if c["symbol"] == "KSOVV2"]
    assert ksov == [{"symbol": "KSOVV2", "amount": 3.0, "chain": "korechain"}]
