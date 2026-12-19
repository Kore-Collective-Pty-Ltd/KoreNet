"""The bridge's job is to make 'a refused callback cannot post' structural."""

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_node import BankNode  # noqa: E402
from callback_bridge import (  # noqa: E402
    CallbackBridgeError,
    bridge_callback,
)

from korenet_infrastructure.banking_rails.bank_posting_adapter import (  # noqa: E402
    BankPostingAdapter,
    BankPostingError,
)
from korenet_infrastructure.banking_rails.bank_profiles import (  # noqa: E402
    CSOB_SK_PROFILE,
    STANDARD_BANK_PROFILE,
)

SECRET = "s3cret"
BIC = "CEKOSKBX"


def _node():
    return BankNode(
        registered_bics=(BIC,),
        environ={f"BANK_NODE_CALLBACK_SECRET_{BIC}": SECRET},
    )


def _adapter(profile=CSOB_SK_PROFILE):
    rows = []
    return BankPostingAdapter(profile, rows.append), rows


def _body(**over):
    payload = {
        "statementId": "ST-1",
        "bankReference": "BANKREF-1",
        "receivedAt": "2026-09-22T00:00:00Z",
        "currency": "EUR",
        "entries": [
            {
                "entryRef": "E1",
                "amount": "100.00",
                "direction": "CREDIT",
                "valueDate": "2026-09-22",
            }
        ],
    }
    payload.update(over)
    return json.dumps(payload).encode()


def _signed(node, body):
    import hashlib
    import hmac

    sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return node.handle_callback(BIC, body, sig)


def test_accepted_callback_posts_to_the_ledger():
    node, (adapter, rows) = _node(), _adapter()
    body = _body()
    outcome = _signed(node, body)
    assert outcome.accepted is True

    bridged = bridge_callback(outcome, body, adapter)
    assert bridged.accepted is True
    assert bridged.posted.posted_count == 1
    assert bridged.posted.funds_credited is True
    assert len(rows) == 1


def test_refused_callback_never_reaches_the_ledger():
    node, (adapter, rows) = _node(), _adapter()
    body = _body()
    outcome = node.handle_callback(BIC, body, "sha256=" + "0" * 64)
    assert outcome.accepted is False

    bridged = bridge_callback(outcome, body, adapter)
    assert bridged.accepted is False
    assert bridged.posted is None
    assert rows == [], "a refused callback must not post"


def test_unregistered_bank_callback_does_not_post():
    node, (adapter, rows) = _node(), _adapter()
    body = _body()
    outcome = node.handle_callback("NOSUCHBIC", body, "sig")
    bridged = bridge_callback(outcome, body, adapter)
    assert bridged.accepted is False
    assert rows == []


def test_evidence_cannot_be_forged_by_the_caller():
    """A plain object claiming acceptance still has no hash to trace to."""

    class Forged:
        accepted = True
        bic = BIC
        body_sha256 = ""

    adapter, rows = _adapter()
    with pytest.raises(CallbackBridgeError, match="OUTCOME_HASH_MISSING"):
        bridge_callback(Forged(), _body(), adapter)
    assert rows == []


def test_callback_for_one_bank_cannot_post_against_anothers_vault():
    node = _node()
    adapter, rows = _adapter(STANDARD_BANK_PROFILE)
    body = _body()
    outcome = _signed(node, body)
    with pytest.raises(CallbackBridgeError, match="BIC_ADAPTER_MISMATCH"):
        bridge_callback(outcome, body, adapter)
    assert rows == []


def test_missing_direction_does_not_default_to_credit():
    node, (adapter, rows) = _node(), _adapter()
    body = _body(
        entries=[{"entryRef": "E1", "amount": "1.00", "valueDate": "2026-09-22"}]
    )
    outcome = _signed(node, body)
    with pytest.raises(CallbackBridgeError, match="CALLBACK_ENTRY_DIRECTION"):
        bridge_callback(outcome, body, adapter)
    assert rows == []


def test_empty_entry_list_is_refused():
    node, (adapter, rows) = _node(), _adapter()
    body = _body(entries=[])
    outcome = _signed(node, body)
    with pytest.raises(CallbackBridgeError, match="CALLBACK_ENTRIES_MISSING"):
        bridge_callback(outcome, body, adapter)


def test_missing_bank_reference_is_refused():
    node, (adapter, rows) = _node(), _adapter()
    body = _body()
    payload = json.loads(body)
    del payload["bankReference"]
    body = json.dumps(payload).encode()
    outcome = _signed(node, body)
    with pytest.raises(CallbackBridgeError, match="CALLBACK_FIELD_MISSING"):
        bridge_callback(outcome, body, adapter)
    assert rows == []


def test_unbalanced_callback_posts_nothing():
    node, (adapter, rows) = _node(), _adapter()
    body = _body(openingBalance="0.00", closingBalance="999.00")
    outcome = _signed(node, body)
    with pytest.raises(BankPostingError, match="BANK_STATEMENT_UNBALANCED"):
        bridge_callback(outcome, body, adapter)
    assert rows == []


def test_balanced_callback_posts_every_entry():
    node, (adapter, rows) = _node(), _adapter()
    body = _body(
        openingBalance="10.00",
        closingBalance="110.00",
        entries=[
            {
                "entryRef": "E1",
                "amount": "100.00",
                "direction": "CREDIT",
                "valueDate": "2026-09-22",
            }
        ],
    )
    outcome = _signed(node, body)
    bridged = bridge_callback(outcome, body, adapter)
    assert bridged.posted.posted_count == 1
    assert len(rows) == 1


def test_replayed_callback_does_not_double_post():
    node, (adapter, rows) = _node(), _adapter()
    body = _body()
    first = bridge_callback(_signed(node, body), body, adapter)
    second = bridge_callback(_signed(node, body), body, adapter)
    assert first.posted.posted_count == 1
    assert second.posted.posted_count == 0
    assert len(rows) == 1
