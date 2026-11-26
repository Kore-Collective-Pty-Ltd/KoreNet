"""Pay-pack acknowledgement and tracking must come from the rail, not from us.

`bank_ack` previously rendered as ``ACK-{trn}`` -- our own transaction reference
with a prefix -- and the two tracking flags were literal ``True``. All three were
emitted identically whether the rail reported ACSC, ACSP or a rejection.
"""

import os

os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-0123456789abcdef")

from korenet_infrastructure.services.bank_brand_profiles import resolve_bank_profile
from korenet_infrastructure.services.bank_documentation_generator import (
    BankDocumentContext,
)
from korenet_infrastructure.services.pay_pack_bridge import build_template_tx


def _ctx(**kw):
    base = dict(
        transaction_id="TX",
        amount=100.0,
        currency="ZAR",
        kore_id="KID",
        uetr="11111111-1111-4111-8111-111111111111",
        transaction_reference="TRN-123",
    )
    base.update(kw)
    return BankDocumentContext(**base)


def test_no_acknowledgement_is_reported_as_absent():
    tx = build_template_tx(_ctx(), resolve_bank_profile(None))

    assert tx["bank_ack"] == ""
    assert "TRN-123" not in tx["bank_ack"]  # never derived from our own reference
    assert tx["transfer_track_ok"] is False
    assert tx["uetr_search_ok"] is False


def test_rail_supplied_acknowledgement_is_carried_through():
    tx = build_template_tx(
        _ctx(
            bank_ack="GPI-ACSC-9F2C",
            transfer_track_ok=True,
            uetr_search_ok=True,
        ),
        resolve_bank_profile(None),
    )

    assert tx["bank_ack"] == "GPI-ACSC-9F2C"
    assert tx["transfer_track_ok"] is True
    assert tx["uetr_search_ok"] is True
