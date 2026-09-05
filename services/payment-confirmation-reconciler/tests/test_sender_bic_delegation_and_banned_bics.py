"""Sender BIC is delegated to koreswiftnet, and banned BICs never reach the network."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pcr import transmit as transmit_mod  # noqa: E402
from pcr.config import Settings, is_banned_bic  # noqa: E402


def _settings(**env) -> Settings:
    for key, value in env.items():
        os.environ[key] = value
    try:
        return Settings()
    finally:
        for key in env:
            os.environ.pop(key, None)


def test_transmit_configured_without_static_sender_bic():
    s = _settings(
        SWIFT_GATEWAY_URL="http://swift-gateway.default.svc.cluster.local:8080"
    )
    assert s.sender_bic == ""
    assert s.transmit_configured is True


def test_transmit_not_configured_without_gateway():
    assert _settings().transmit_configured is False


def test_transmit_fails_closed_without_a_sender_bic():
    # koreswiftnet pads an empty SenderBic to XXXXXXXXXXX, so refuse rather than
    # put a malformed sender on the wire.
    s = _settings(SWIFT_GATEWAY_URL="http://gw")
    with pytest.raises(transmit_mod.TransmitUnavailable):
        transmit_mod._sender_fields(s)


def test_sender_bic_included_when_explicitly_configured():
    s = _settings(SWIFT_GATEWAY_URL="http://gw", KORE_SENDER_BIC="MGTCBEBEECL")
    assert transmit_mod._sender_fields(s) == {"senderBic": "MGTCBEBEECL"}


@pytest.mark.parametrize(
    "bic",
    [
        "MABORBEAXXX",  # fake Euroclear (genuine: MGTCBEBEECL)
        "MABORBEBBRU",
        "FIABORJX",  # fake FNB, was in ops.bank_profile (genuine: FIRNZAJJ)
        "FIABORJ1",
        "CABORJJ",  # fake Capitec (genuine: CABLZAJJ)
        "BABORJX",  # fake Barclays (genuine: BARCGB22)
        "IMABORWK",
        "ECABOROTG",
        "maborbeaxxx",
    ],
)
def test_abor_bics_are_banned(bic):
    assert is_banned_bic(bic) is True


@pytest.mark.parametrize(
    "bic",
    [
        "MGTCBEBEECL",
        "FIRNZAJJ",
        "IVESZAJJ",
        "ABSAZAJJ",
        "NEDSZAJJ",
        "CABLZAJJ",
        "BARCGB22",
        "EBILAEAD",
        "MEBLAEAD",
        "DEUTDEFF",
        "",
        None,
    ],
)
def test_genuine_bics_are_not_banned(bic):
    assert is_banned_bic(bic) is False


def test_transmit_rejects_banned_receiver_bic():
    s = _settings(SWIFT_GATEWAY_URL="http://gw")
    with pytest.raises(transmit_mod.BannedBicRejected):
        asyncio.run(
            transmit_mod.transmit_mt199_confirmation(
                receiver_bic="MABORBEAXXX",
                uetr="u",
                correlation_id="c",
                payload={},
                lick_signature="sig",
                settings=s,
            )
        )


def test_transmit_rejects_banned_sender_bic():
    s = _settings(SWIFT_GATEWAY_URL="http://gw", KORE_SENDER_BIC="MABORBEAXXX")
    assert s.sender_bic_is_banned is True
    with pytest.raises(transmit_mod.BannedBicRejected):
        asyncio.run(
            transmit_mod.transmit_pacs028_status_request(
                receiver_bic="DEUTDEFF",
                uetr="u",
                correlation_id="c",
                payload={},
                lick_signature="sig",
                settings=s,
            )
        )
