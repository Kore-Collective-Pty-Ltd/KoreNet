import os, sys
from datetime import datetime

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from kip_pack.messages.swift_mt103 import MT103Data, build_mt103_text
from kip_pack.messages.iso_pacs008 import build_pacs008_xml


def test_mt103_contains_koreid_and_ack():
    d = MT103Data(
        trn="TRN-001",
        amount=1000.00,
        ccy="USD",
        value_date=datetime(2025, 9, 21),
        ordering_customer="Kore Treasury",
        ordering_bic="KORENETVXXX",
        receiver_bic="CITIUS33XXX",
        beneficiary_name="ACME LTD",
        beneficiary_account="1560706447",
        remittance_lines=["KORE-TXN-ABCDEFGH-ABCD", "Payment for services"],
        uetr="11111111-1111-1111-1111-111111111111",
    )
    msg = build_mt103_text(d)
    assert "KORE-TXN-" in msg
    assert "/ACK/REQUEST ACKNOWLEDGMENT" in msg
    assert ":59:/1560706447" in msg


def test_pacs008_contains_uetr_and_koreid():
    xml = build_pacs008_xml(
        message_id="TRN-002",
        amount=2000.00,
        ccy="USD",
        beneficiary_name="ACME LTD",
        beneficiary_account="1560706447",
        kore_id="KORE-TXN-HGFEDCBA-DCBA",
        uetr="22222222-2222-2222-2222-222222222222",
    )
    assert "22222222-2222-2222-2222-222222222222" in xml
    assert "KORE-TXN-HGFEDCBA-DCBA" in xml
