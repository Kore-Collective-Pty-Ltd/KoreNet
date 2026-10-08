import os
import shutil
from Tools import generate_payment


def test_generate_instruction_tmp(tmp_path):
    outdir = tmp_path / "out"
    payment = {
        "id": "TEST-1",
        "amount": 1000.0,
        "currency": "GBP",
        "debtor_name": "PAYER",
        "debtor_iban": "GB33BUKB20201555555555",
        "beneficiary_name": "FOUNDATION THE ONE AND ONLY STAR",
        "beneficiary_iban": "CH6108735628900000402",
        "bic": "BARCCHGG",
        "beneficiary_address": "Barclays Bank (Suisse) S.A., Chemin de Grange-Canal 18-20, P.O. Box 3941, 1211 Geneva 3, Switzerland",
        "reference": "Settlement",
    }

    paths = generate_payment.generate_instruction(str(outdir), payment)
    assert os.path.exists(paths["json"])
    assert os.path.exists(paths["xml"])

    with open(paths["json"], "r", encoding="utf-8") as f:
        txt = f.read()
    assert "FOUNDATION THE ONE AND ONLY STAR" in txt

    with open(paths["xml"], "r", encoding="utf-8") as f:
        xml = f.read()
    assert "<BIC>BARCCHGG</BIC>" in xml
