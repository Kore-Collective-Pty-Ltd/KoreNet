"""Parse scanner inputs on each CI Python version without executing them."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "filename",
    [
        "execute_comprehensive_multi_transfer_release_workflow.py",
        "generate_hsbc_hk_settlements_kip_packs.py",
        "generate_emirates_nbd_450k_aed_deep_root_trace.py",
        "generate_ncba_190k_usd_deep_root_trace.py",
        "issue_koreone_global_black_visa_infinity_production.py",
    ],
)
def test_drift_inputs_parse_on_ci_python(filename):
    source = (ROOT / filename).read_text(encoding="utf-8-sig")
    ast.parse(source, filename=filename)
