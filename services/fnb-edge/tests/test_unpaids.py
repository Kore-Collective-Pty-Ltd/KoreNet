"""Unpaids retrieval sits on the read side of a money path.

The properties that matter are negative: it must refuse rather than return an
empty page, and a refusal must never be mistakable for "no rejects".
"""

from __future__ import annotations

import json
import os
import sys

import pytest

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

for _name in ("app", "config", "eventbus", "fnb_client", "fnb_qa_client", "fnb_transport",
              "qa_calendar", "unpaids"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

from fnb_client import FnbUpstreamError  # noqa: E402
from unpaids import (  # noqa: E402
    UNPAIDS_PATH,
    flatten_unpaids,
    is_last_page,
    retrieve_filtered_unpaids,
)

SAMPLE = {
    "groupHeader": {
        "instructionId": "INSTR-1",
        "messagePagination": {"lastPageIndicator": "true", "currentPageNumber": "1"},
    },
    "customerUnpaidsPaymentStatusReportList": [
        {
            "instructionId": "INSTR-1",
            "groupStatus": "PART",
            "originalPaymentInformation": [
                {
                    "debtorAccount": "63001721124",
                    "transactionInfoAndStatus": [
                        {
                            "creditorAccount": "63001456911",
                            "originalEndToEndId": "E2E-1",
                            "transactionStatus": "RJCT",
                            "statusReasonInformation": [
                                {"reason": "AC04", "additionalInformation": "Closed account"}
                            ],
                        },
                        {
                            "creditorAccount": "63001456912",
                            "originalEndToEndId": "E2E-2",
                            "transactionStatus": "RJCT",
                            "statusReasonInformation": [{"reason": "AM04"}],
                        },
                    ],
                }
            ],
        }
    ],
}


class _StubClient:
    """Stands in for FnbClient.forward without touching the network."""

    def __init__(self, status=200, content=b"{}"):
        self.status = status
        self.content = content
        self.calls = []

    def forward(self, method, path, *, correlation_id, body=None, content_type=None):
        self.calls.append(
            {"method": method, "path": path, "correlation_id": correlation_id,
             "body": body, "content_type": content_type}
        )
        return self.status, {}, self.content


def test_calls_the_documented_path_through_the_edge_transport():
    client = _StubClient(content=json.dumps(SAMPLE).encode())
    retrieve_filtered_unpaids(client, {"instructionId": "INSTR-1"}, correlation_id="c1")
    call = client.calls[0]
    assert call["method"] == "POST"
    assert call["path"] == UNPAIDS_PATH
    assert call["content_type"] == "application/json"
    assert json.loads(call["body"]) == {"instructionId": "INSTR-1"}


def test_flattens_to_one_row_per_transaction():
    client = _StubClient(content=json.dumps(SAMPLE).encode())
    page = retrieve_filtered_unpaids(client, {}, correlation_id="c1")
    assert [t.original_end_to_end_id for t in page.transactions] == ["E2E-1", "E2E-2"]
    first = page.transactions[0]
    assert first.debtor_account == "63001721124"
    assert first.transaction_status == "RJCT"
    assert first.reasons[0]["reason"] == "AC04"
    assert page.last_page is True


def test_a_refusal_raises_and_never_looks_like_zero_rejects():
    client = _StubClient(status=403, content=b'{"code":"AG01","text":"TRANSACTION FORBIDDEN"}')
    with pytest.raises(FnbUpstreamError) as excinfo:
        retrieve_filtered_unpaids(client, {}, correlation_id="c1")
    assert "HTTP 403" in str(excinfo.value)
    assert "AG01 TRANSACTION FORBIDDEN" in str(excinfo.value)
    assert excinfo.value.status == 403


def test_non_json_body_raises_rather_than_parsing_to_empty():
    client = _StubClient(content=b"<html>gateway</html>")
    with pytest.raises(FnbUpstreamError, match="not JSON"):
        retrieve_filtered_unpaids(client, {}, correlation_id="c1")


def test_json_array_body_is_rejected():
    client = _StubClient(content=b"[]")
    with pytest.raises(FnbUpstreamError, match="not a JSON object"):
        retrieve_filtered_unpaids(client, {}, correlation_id="c1")


def test_missing_pagination_means_not_the_last_page():
    assert is_last_page({}) is False
    assert is_last_page({"groupHeader": {}}) is False
    assert is_last_page({"groupHeader": {"messagePagination": {"lastPageIndicator": True}}}) is True


def test_malformed_nesting_yields_no_rows_instead_of_raising():
    # A shape we did not expect must not crash the reader; it simply carries no rows,
    # and the raw body is retained for inspection.
    assert flatten_unpaids({"customerUnpaidsPaymentStatusReportList": "not-a-list"}) == []
    assert flatten_unpaids({"customerUnpaidsPaymentStatusReportList": [None]}) == []


def test_raw_body_is_retained_so_a_contract_change_stays_visible():
    extended = dict(SAMPLE, unexpectedField="kept")
    client = _StubClient(content=json.dumps(extended).encode())
    page = retrieve_filtered_unpaids(client, {}, correlation_id="c1")
    assert json.loads(page.raw)["unexpectedField"] == "kept"
    assert page.parsed["unexpectedField"] == "kept"
