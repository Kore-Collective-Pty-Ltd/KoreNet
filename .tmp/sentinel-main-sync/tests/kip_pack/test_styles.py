import os
import json
import tempfile
from datetime import datetime, timezone
from kip_pack.pack_builder import PaymentContext, build_kip_pack


def _ctx(bank_style: str) -> PaymentContext:
    return PaymentContext(
        pid="PID-TEST",
        uetr="11111111-1111-1111-1111-111111111111",
        trn="TRNTEST",
        amount=1000.0,
        ccy="USD",
        value_date=datetime.now(timezone.utc),
        sender_bank_bic="KORENETVXXX",
        receiver_bank_bic="CITIUS33XXX",
        ordering_customer="Kore Treasury",
        beneficiary_name="ACME LTD",
        beneficiary_account="1560706447",
        kore_id="KORE-TXN-ABCDEFGH-ABCD",
        mode="swift",
        beneficiary_country="US",
        bank_style=bank_style,
    )


def test_generate_slip_pdf_docx_for_styles(tmp_path):
    for style in ["absa", "barclays", "standard_bank", "nedbank", "capitec", "fnb"]:
        ctx = _ctx(style)
        out = build_kip_pack(ctx, str(tmp_path), layout="slip")
        assert os.path.exists(out["pdf"]) and os.path.getsize(out["pdf"]) > 0
        assert os.path.exists(out["docx"]) and os.path.getsize(out["docx"]) > 0
