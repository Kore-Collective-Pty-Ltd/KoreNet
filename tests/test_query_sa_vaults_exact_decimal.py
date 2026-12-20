"""_query_sa_vaults.py emits money fields as exact decimal strings, not floats."""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import _query_sa_vaults as q  # noqa: E402

MONEY_FIELDS = (
    "Balance",
    "DailyLimit",
    "WeeklyLimit",
    "PerTxLimit",
    "_credit_line_zar",
    "_card_limit_zar",
)


def _records():
    pairing = q._synthesize_pairing_vault(
        {
            "VaultId": "V-1",
            "BankName": "ABSA",
            "Jurisdiction": "SOUTH_AFRICA",
            "AuthorizedSigners": ["jane.doe"],
        }
    )
    return [*q._synthesize_investec_roster(), q._synthesize_strategic5(), pairing]


def test_no_float_money_in_synthesised_vaults():
    for rec in _records():
        for key in MONEY_FIELDS:
            if key in rec:
                assert isinstance(rec[key], str), (rec["Id"], key, rec[key])
                assert Decimal(rec[key]).is_finite()
        assert not any(isinstance(v, float) for v in rec.values()), rec["Id"]


def test_roster_values_are_exact_source_decimals():
    roster = q._synthesize_investec_roster()
    for rec, (_name, _slug, _kind, credit, balance, card) in zip(
        roster, q.INVESTEC_ROSTER
    ):
        assert Decimal(rec["Balance"]) == balance
        assert Decimal(rec["_credit_line_zar"]) == credit
        assert Decimal(rec["DailyLimit"]) == Decimal(rec["PerTxLimit"]) == card
        assert Decimal(rec["WeeklyLimit"]) == card * 5
    s5 = q._synthesize_strategic5()
    assert s5["Balance"] == "75000000000.00"
    assert s5["WeeklyLimit"] == "5000000000.00"


def test_output_round_trips_through_json_and_stays_consumer_compatible():
    # generate_sa_vault_packs_all.py reads float(vault.get("Balance") or 0.0):
    # the string form must yield the same number the legacy float output did.
    legacy = {"Balance": 75000000000.0, "DailyLimit": 0.0}
    out = json.loads(json.dumps(_records(), default=str))
    s5 = next(r for r in out if r["Id"] == q.STRATEGIC5["vault_id"])
    assert float(s5["Balance"] or 0.0) == legacy["Balance"]
    pairing = next(r for r in out if r["Id"] == "V-1")
    assert float(pairing["DailyLimit"] or 0.0) == legacy["DailyLimit"]


@pytest.mark.parametrize("bad", [1.5, 1, "1.00", Decimal("NaN")])
def test_money_str_fails_closed_on_non_decimal(bad):
    with pytest.raises(ValueError):
        q._money_str(bad)
