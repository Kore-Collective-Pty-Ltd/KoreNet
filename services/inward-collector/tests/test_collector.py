"""Collector tests. All HTTP is mocked - no network, no bank, no cluster."""

from __future__ import annotations

import json

import httpx
import pytest
from collector.config import Settings
from collector.investec_source import CollectorSourceError, InvestecSource
from collector.normalise import NormalisationError, normalise_investec_transactions
from collector.run import run_collection
from collector.sink import IciSink, SinkError, sign

ACCOUNTS = {
    "data": {
        "accounts": [
            {
                "accountId": "172878438321",
                "accountNumber": "10010206147",
                "accountName": "Mr B W Maiden",
                "currency": "ZAR",
            }
        ]
    }
}

TXNS = {
    "data": {
        "transactions": [
            {
                "type": "CREDIT",
                "transactionType": "Deposits",
                "description": "INWARD SWIFT TRANSFER",
                "postingDate": "2026-08-12",
                "valueDate": "2026-08-12",
                "amount": 50000.00,
            },
            {
                "type": "DEBIT",
                "transactionType": "FeesAndInterest",
                "description": "SERVICE FEE",
                "postingDate": "2026-08-13",
                "valueDate": "2026-08-13",
                "amount": 120.50,
            },
        ]
    }
}


def _settings(**over):
    base = dict(
        investec_client_id="cid",
        investec_client_secret="secret",
        investec_api_key="apikey",
        ici_webhook_secret="test-secret",
        ici_url="http://ici.local",
    )
    base.update(over)
    return Settings(**base)


def _source(handler) -> InvestecSource:
    return InvestecSource(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )


# --- normalisation ---------------------------------------------------------


def test_direction_comes_from_the_bank_never_guessed():
    with pytest.raises(NormalisationError) as exc:
        normalise_investec_transactions(
            "10010206147",
            "ZAR",
            "2026-08-01",
            "2026-08-14",
            [{"type": "MYSTERY", "amount": 1}],
        )
    assert "never be guessed" in str(exc.value)


def test_amounts_are_exact_strings_not_floats():
    stmt = normalise_investec_transactions(
        "10010206147",
        "ZAR",
        "2026-08-01",
        "2026-08-14",
        TXNS["data"]["transactions"],
    )
    assert stmt["entries"][0]["amount"] == "50000.00"
    assert stmt["entries"][1]["amount"] == "120.50"
    assert all(isinstance(e["amount"], str) for e in stmt["entries"])


def test_no_bank_reference_is_invented():
    stmt = normalise_investec_transactions(
        "10010206147",
        "ZAR",
        "2026-08-01",
        "2026-08-14",
        TXNS["data"]["transactions"],
    )
    assert all(e["accountServicerReference"] is None for e in stmt["entries"])


def test_statement_reference_is_declared_as_a_collection_id():
    stmt = normalise_investec_transactions(
        "10010206147", "ZAR", "2026-08-01", "2026-08-14", []
    )
    assert stmt["statementReference"].startswith("investec-api:")


def test_upstream_payload_is_carried_through_verbatim():
    stmt = normalise_investec_transactions(
        "10010206147",
        "ZAR",
        "2026-08-01",
        "2026-08-14",
        TXNS["data"]["transactions"],
    )
    upstream = json.loads(stmt["upstreamPayload"])
    assert upstream["transactions"] == TXNS["data"]["transactions"]


# --- source ----------------------------------------------------------------


def test_source_fails_closed_without_credentials():
    src = InvestecSource(Settings(investec_client_id=None))
    with pytest.raises(CollectorSourceError):
        src.list_accounts()


def test_source_raises_on_non_200():
    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        return httpx.Response(503, text="upstream down")

    with pytest.raises(CollectorSourceError) as exc:
        _source(handler).list_accounts()
    assert "503" in str(exc.value)


def test_source_reads_accounts_and_transactions():
    def handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        if request.url.path.endswith("/accounts"):
            return httpx.Response(200, json=ACCOUNTS)
        return httpx.Response(200, json=TXNS)

    src = _source(handler)
    assert src.list_accounts()[0]["accountNumber"] == "10010206147"
    assert len(src.get_transactions("1", "2026-08-01", "2026-08-14")) == 2


# --- sink ------------------------------------------------------------------


def test_sink_signs_the_exact_bytes_it_sends():
    seen = {}

    def handler(request):
        seen["body"] = request.content
        seen["sig"] = request.headers.get("X-Kore-Signature")
        return httpx.Response(201, json={"isNew": True})

    sink = IciSink(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    sink.deliver({"account": "1"}, correlation_id="cid")
    assert seen["sig"] == sign("test-secret", seen["body"])


def test_sink_raises_when_ici_rejects():
    def handler(request):
        return httpx.Response(422, text="bad statement")

    sink = IciSink(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(handler))
    )
    with pytest.raises(SinkError):
        sink.deliver({"account": "1"}, correlation_id="cid")


def test_sink_fails_closed_without_secret():
    sink = IciSink(_settings(ici_webhook_secret=None))
    with pytest.raises(SinkError):
        sink.deliver({"account": "1"}, correlation_id="cid")


# --- full run --------------------------------------------------------------


def _run(sink_handler, source_handler=None):
    def default_source(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        if request.url.path.endswith("/accounts"):
            return httpx.Response(200, json=ACCOUNTS)
        return httpx.Response(200, json=TXNS)

    src = _source(source_handler or default_source)
    sink = IciSink(
        _settings(), client=httpx.Client(transport=httpx.MockTransport(sink_handler))
    )
    return run_collection(_settings(), src, sink, correlation_id="cid")


def test_successful_run_delivers_and_reports():
    result = _run(lambda r: httpx.Response(201, json={"isNew": True}))
    assert result.ok
    assert result.accounts[0].collected == 2
    assert result.accounts[0].delivered is True
    assert result.to_dict()["accountsFailed"] == 0


def test_a_failing_account_is_reported_not_swallowed():
    result = _run(lambda r: httpx.Response(500, text="ici down"))
    assert result.ok is False
    assert result.accounts[0].delivered is False
    assert "SinkError" in (result.accounts[0].error or "")
    assert result.to_dict()["accountsFailed"] == 1


def test_no_transactions_delivers_nothing_rather_than_an_empty_statement():
    def source_handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        if request.url.path.endswith("/accounts"):
            return httpx.Response(200, json=ACCOUNTS)
        return httpx.Response(200, json={"data": {"transactions": []}})

    delivered = {"called": False}

    def sink_handler(request):
        delivered["called"] = True
        return httpx.Response(201, json={"isNew": True})

    result = _run(sink_handler, source_handler)
    assert result.accounts[0].collected == 0
    assert result.accounts[0].delivered is False
    assert delivered["called"] is False


def test_account_without_currency_is_refused_not_assumed():
    def source_handler(request):
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        if request.url.path.endswith("/accounts"):
            return httpx.Response(
                200,
                json={"data": {"accounts": [{"accountId": "1", "accountNumber": "9"}]}},
            )
        return httpx.Response(200, json=TXNS)

    result = _run(lambda r: httpx.Response(201, json={}), source_handler)
    assert "refusing to assume" in (result.accounts[0].error or "")
