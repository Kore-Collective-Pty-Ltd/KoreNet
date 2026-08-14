"""Every evidence payload must be JSON-serialisable.

Postgres returns numeric(38,4) as Decimal, which json.dumps cannot encode - the
evidence endpoint returned HTTP 500 for any row read back from the durable store.
Money is contractually an exact decimal STRING, so the store must convert it.
"""

from __future__ import annotations

import json
from decimal import Decimal

from ici.models import AckSource, BankRole, InwardConfirmation, StatementEntry


def test_evidence_dict_is_json_serialisable_with_string_amount():
    conf = InwardConfirmation(
        uetr="33405611-69b2-4547-a3ca-c1ce0f91466a",
        bank_reference="MT910-20260102-3F205FD5",
        source=AckSource.MT910,
        bank_role=BankRole.ACCOUNT_SERVICER,
        amount="50000.0000",
        currency="ZAR",
        raw_payload="{1:F01FIRNZAJJAXXX}",
    )
    encoded = json.dumps(conf.evidence_dict())
    assert '"amount": "50000.0000"' in encoded
    assert '"rawPayload"' in encoded


def test_decimal_amount_would_break_json_encoding():
    """Guards the exact failure mode: a Decimal must never reach the response."""
    conf = InwardConfirmation(
        uetr="u",
        bank_reference="r",
        source=AckSource.MT910,
        amount=Decimal("50000.0000"),  # type: ignore[arg-type]
    )
    try:
        json.dumps(conf.evidence_dict())
    except TypeError as exc:
        assert "Decimal" in str(exc)
    else:
        raise AssertionError("expected a Decimal to be rejected by json.dumps")


def test_statement_dict_is_json_serialisable():
    from ici.models import InwardStatement

    stmt = InwardStatement(
        statement_reference="STMT-1",
        account="1301599765",
        source=AckSource.MT940,
        opening_balance="1000000.00",
        entries=(StatementEntry(amount="250000.00", currency="USD"),),
        raw_payload=":20:STMT-1",
    )
    encoded = json.dumps(stmt.to_dict())
    assert '"rawPayload"' in encoded
    assert '"amount": "250000.00"' in encoded
