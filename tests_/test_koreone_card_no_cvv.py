"""KoreOne card helpers must never generate, carry or render a CVV (PCI-DSS 3.3.2)."""

import ast
import json
from pathlib import Path
from typing import Optional

import pytest

from korenet_infrastructure.sovereign.emergency_payroll_welcome import (
    _card_block_html,
    _card_block_lines,
    write_card_details_json,
)
from korenet_infrastructure.sovereign.koreone_card import (
    build_koreone_card_pair,
    resolve_employee_cards,
)


def test_generated_card_pair_has_no_cvv():
    pair = build_koreone_card_pair("EMP-TEST-001")
    for card in pair.values():
        assert "card_cvv" not in card
        assert "cvv" not in card


def test_stored_cvv_is_not_carried_through_resolution():
    pair = build_koreone_card_pair("EMP-TEST-002")
    stored = {**pair["physical"], "card_cvv": "999", "cvv": "999"}
    cards = resolve_employee_cards({"card_loads": [stored]}, "EMP-TEST-002")
    for card in cards.values():
        assert "card_cvv" not in card
        assert "cvv" not in card


def test_welcome_renderings_and_card_details_omit_cvv(tmp_path):
    card = build_koreone_card_pair("EMP-TEST-003")["physical"]
    assert not any("CVV" in line for line in _card_block_lines(card, title="PHYSICAL"))
    assert "CVV" not in _card_block_html(card, title="PHYSICAL")

    name = write_card_details_json(
        tmp_path, {"card_loads": []}, employee_id="EMP-TEST-003"
    )
    payload = json.loads((tmp_path / name).read_text(encoding="utf-8"))
    assert "cvv" not in json.dumps(payload).lower()


CRM_APP = Path(__file__).parents[1] / "services" / "crm-portal" / "app.py"


def _crm_mask_pan():
    tree = ast.parse(CRM_APP.read_text(encoding="utf-8"))
    node = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_mask_pan"
    )
    namespace = {"Optional": Optional}
    exec(
        compile(ast.Module(body=[node], type_ignores=[]), str(CRM_APP), "exec"),
        namespace,
    )
    return namespace["_mask_pan"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("4111111111111111", "411111******1111"),
        ("4111 1111 1111 1111", "411111******1111"),
        ("4111-1111-1111-1111", "411111******1111"),
        ("4111111111111", "411111***1111"),
        ("411111******1111", "411111******1111"),
        ("1234", "1234"),
        (None, None),
        ("", ""),
    ],
)
def test_crm_mask_pan_truncates_only_full_pans(raw, expected):
    assert _crm_mask_pan()(raw) == expected


def test_crm_portal_has_no_cvv_generators():
    source = CRM_APP.read_text(encoding="utf-8")
    assert "_generate_card_cvv" not in source
    assert "_generate_sovereign_card_cvv" not in source
