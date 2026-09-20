import os
import pytest
from tools.generate_kip_report import generate_kip_report


def test_generate_pdf(tmp_path):
    src = os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "transactions",
        "1b_dixon_transaction_kip.json",
    )
    out = tmp_path / "kip_test.pdf"
    generate_kip_report(src, str(out))
    assert out.exists()
    assert out.stat().st_size > 1000  # pdf should be non-trivial
