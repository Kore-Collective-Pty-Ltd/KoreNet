"""Proof-of-Payment / Pay-Pack settlement status must be REAL, never fabricated.

Locks the fail-closed behaviour: an unverified payment is PENDING with no
blockchain anchor; only an explicitly-verified settlement outcome yields
SETTLED + a real anchor. Standalone (no auth/HTTP) so it does not depend on the
bank-documentation API fixture.
"""

import os

os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-0123456789abcdef")

from korenet_infrastructure.services.bank_brand_profiles import resolve_bank_profile
from korenet_infrastructure.services.bank_documentation_generator import (
    BankDocumentContext,
    generate_blackscreen_txt,
    generate_proof_of_payment_txt,
    verify_settlement,
)
from korenet_infrastructure.services.pay_pack_bridge import build_template_tx


def _ctx(**kw):
    base = dict(
        transaction_id="TX",
        amount=100.0,
        currency="ZAR",
        kore_id="KID",
        uetr="11111111-1111-4111-8111-111111111111",
    )
    base.update(kw)
    return BankDocumentContext(**base)


def test_pop_unverified_is_pending_no_anchor():
    pop = generate_proof_of_payment_txt(_ctx())
    assert "PENDING - SETTLEMENT UNVERIFIED" in pop
    assert "SETTLED - FINAL" not in pop
    assert "Blockchain Anchor" not in pop  # no fabricated anchor


def test_pop_verified_is_settled_with_real_anchor():
    pop = generate_proof_of_payment_txt(
        _ctx(
            settlement_confirmed=True,
            settlement_reference="SETL-REF-9",
            blockchain_anchor="0xREALTX",
        )
    )
    assert "SETTLED - FINAL" in pop
    assert "SETL-REF-9" in pop
    assert "0xREALTX" in pop


def test_blackscreen_status_derived():
    assert "PENDING - SETTLEMENT UNVERIFIED" in generate_blackscreen_txt(_ctx())
    assert "SETTLED T+0" in generate_blackscreen_txt(_ctx(settlement_confirmed=True))


def test_verify_settlement_fail_closed_without_url(monkeypatch):
    import korenet_infrastructure.services.bank_documentation_generator as g

    monkeypatch.setattr(g, "SETTLEMENT_STATUS_URL", "")
    out = g.verify_settlement("KID", "UETR")
    assert out["confirmed"] is False
    assert out["anchor"] == ""


def test_pay_pack_bridge_derives_settlement_no_fabrication():
    profile = resolve_bank_profile(None)
    tx_pending = build_template_tx(_ctx(), profile)
    assert tx_pending["settlement_status"] == "PENDING"
    assert tx_pending["confirmed_settlement"] is False
    assert tx_pending["reconciliation_passed"] is False
    assert tx_pending["blockchain_anchor"] == ""  # no fabricated sha256 anchor
    assert tx_pending["gpi_status"] == "ACSP"
    assert tx_pending["gpi_status_description"] == "Accepted Settlement In Process"
    assert tx_pending["apo_state"] == "PENDING"

    tx_settled = build_template_tx(
        _ctx(settlement_confirmed=True, blockchain_anchor="0xREALTX"), profile
    )
    # W22-CAPABILITY: pay_pack_bridge holds no rail/ledger evidence, so even a
    # confirmed ctx flag yields UNCONFIRMED settlement / NOT_EVIDENCED APO —
    # never fabricated SETTLED/SPENDABLE (wave-15 contract).
    assert tx_settled["settlement_status"] == "UNCONFIRMED"
    assert tx_settled["confirmed_settlement"] is True
    assert tx_settled["blockchain_anchor"] == "0xREALTX"
    assert tx_settled["gpi_status"] == "ACSC"
    assert tx_settled["gpi_status_description"] == "Accepted Settlement Completed"
    assert tx_settled["apo_state"] == "NOT_EVIDENCED"
