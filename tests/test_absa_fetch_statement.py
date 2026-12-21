"""ABSA (ABSAZAJJ) statement pull behavior.

The connector must fail closed — an explicit skip via NotImplementedError —
whenever credentials are missing or still Key Vault placeholders. It must never
attempt OAuth with placeholder material, and must surface HTTP failures as
errors (not skips) so the puller records them.
"""

import pytest

from korenet_infrastructure.banking_rails.absa_connector import ABSAConnector


@pytest.fixture(autouse=True)
def _clear_consent_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ABSA_ACCESS_TOKEN", raising=False)


@pytest.fixture()
def connector() -> ABSAConnector:
    return ABSAConnector()


def _arm_credentials(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ABSA_CLIENT_ID", "real-client-id")
    monkeypatch.setenv("ABSA_CLIENT_SECRET", "real-client-secret")
    connector._client_id = "real-client-id"
    connector._client_secret = "real-client-secret"
    connector._oauth_token = "token"


def test_fetch_statement_skips_without_credentials(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ABSA_CLIENT_ID", raising=False)
    monkeypatch.delenv("ABSA_CLIENT_SECRET", raising=False)
    connector._client_id = ""
    connector._client_secret = ""

    with pytest.raises(NotImplementedError):
        connector.fetch_statement("4121771463")


@pytest.mark.parametrize("placeholder", ["REPLACE_ME", "PENDING", "CHANGEME", "TBD"])
def test_fetch_statement_treats_placeholders_as_unset(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch, placeholder: str
) -> None:
    """A Key Vault placeholder must not trigger a live OAuth attempt."""
    connector._client_id = placeholder
    connector._client_secret = placeholder

    with pytest.raises(NotImplementedError):
        connector.fetch_statement("4121771463")


def test_fetch_statement_http_failure_raises_connection_error(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    _arm_credentials(connector, monkeypatch)
    monkeypatch.setattr(
        connector, "_http_get", lambda url, token="", timeout=15: {
            "ok": False,
            "status_code": 503,
            "body": "upstream unavailable",
        }
    )

    with pytest.raises(ConnectionError):
        connector.fetch_statement("4121771463")


def test_fetch_statement_malformed_transactions_raises(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    _arm_credentials(connector, monkeypatch)
    monkeypatch.setattr(
        connector, "_http_get", lambda url, token="", timeout=15: {
            "ok": True,
            "status_code": 200,
            "body": {"data": {"transactions": "not-a-list"}},
        }
    )

    with pytest.raises(ConnectionError):
        connector.fetch_statement("4121771463")


def test_fetch_statement_missing_balance_raises(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    _arm_credentials(connector, monkeypatch)

    def fake_get(url, token="", timeout=15):
        if url.endswith("/balance"):
            return {"ok": True, "status_code": 200, "body": {"data": {}}}
        return {
            "ok": True,
            "status_code": 200,
            "body": {"data": {"transactions": []}},
        }

    monkeypatch.setattr(connector, "_http_get", fake_get)

    with pytest.raises(ConnectionError):
        connector.fetch_statement("4121771463")


def test_fetch_statement_returns_normalized_statement(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    _arm_credentials(connector, monkeypatch)
    captured = {}

    def fake_get(url, token="", timeout=15):
        captured.setdefault("urls", []).append(url)
        if url.endswith("/balance"):
            return {
                "ok": True,
                "status_code": 200,
                "body": {"data": {"currentBalance": "250.00", "currency": "ZAR"}},
            }
        return {
            "ok": True,
            "status_code": 200,
            "body": {
                "data": {
                    "transactions": [
                        {
                            "reference": "SARB-20260205-78F6384A",
                            "amount": "200.00",
                            "creditDebitIndicator": "CRDT",
                            "valueDate": "2026-02-06",
                            "counterparty": "Investec",
                        },
                        {
                            "reference": "FEE-1",
                            "amount": "50.00",
                            "creditDebitIndicator": "DBIT",
                            "valueDate": "2026-02-06",
                        },
                    ]
                }
            },
        }

    monkeypatch.setattr(connector, "_http_get", fake_get)

    statement = connector.fetch_statement(
        "4121771463", since="2026-02-05T00:00:00Z", until="2026-02-07T00:00:00Z"
    )

    assert statement.account == "4121771463"
    assert statement.currency == "ZAR"
    # opening derived as closing - net(entries) = 250 - (200 - 50) = 100
    assert str(statement.opening_balance) == "100.00"
    assert str(statement.closing_balance) == "250.00"
    assert len(statement.entries) == 2
    assert statement.entries[0].side == "CREDIT"
    assert statement.entries[1].side == "DEBIT"
    tx_url = captured["urls"][0]
    assert "accounts/4121771463/transactions" in tx_url
    assert "fromDate=2026-02-05" in tx_url
    assert "toDate=2026-02-07" in tx_url


def test_fetch_statement_tolerates_obie_envelope(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Absa Access returns OBIE-style Data.Transaction/Data.Balance bodies."""
    _arm_credentials(connector, monkeypatch)

    def fake_get(url, token="", timeout=15):
        if url.endswith("/balance"):
            return {
                "ok": True,
                "status_code": 200,
                "body": {
                    "Data": {
                        "Balance": [
                            {
                                "AccountId": "4121771463",
                                "Type": "InterimAvailable",
                                "Amount": {"Amount": "250.00", "Currency": "ZAR"},
                            }
                        ]
                    }
                },
            }
        return {
            "ok": True,
            "status_code": 200,
            "body": {
                "Data": {
                    "Transaction": [
                        {
                            "TransactionReference": "SARB-20260205-78F6384A",
                            "TransactionAmount": {"Amount": "200.00", "Currency": "ZAR"},
                            "CreditDebitIndicator": "Credit",
                            "BookingDateTime": "2026-02-06T10:39:00Z",
                            "TransactionInformation": "SAMOS-RTGS settlement",
                        },
                        {
                            "TransactionReference": "FEE-1",
                            "TransactionAmount": {"Amount": "50.00", "Currency": "ZAR"},
                            "CreditDebitIndicator": "Debit",
                            "BookingDateTime": "2026-02-06T11:00:00Z",
                        },
                    ]
                }
            },
        }

    monkeypatch.setattr(connector, "_http_get", fake_get)

    statement = connector.fetch_statement(
        "4121771463", since="2026-02-05", until="2026-02-07"
    )

    assert statement.account == "4121771463"
    assert statement.currency == "ZAR"
    assert str(statement.opening_balance) == "100.00"
    assert str(statement.closing_balance) == "250.00"
    assert len(statement.entries) == 2
    assert statement.entries[0].side == "CREDIT"
    assert statement.entries[0].entry_ref == "SARB-20260205-78F6384A"
    assert statement.entries[1].side == "DEBIT"


def test_absa_registered_as_statement_connector() -> None:
    """The dispatcher must resolve ABSAZAJJ to a connector with a real reader."""
    from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

    dispatcher = RailDispatcher()
    registered = dispatcher.ensure_statement_connectors()
    assert "ABSAZAJJXXX" in registered
    connector = dispatcher.get_connector("ABSAZAJJ")
    assert connector is not None
    assert dispatcher._has_statement_reader(connector)


def test_fetch_statement_uses_consent_token_when_present(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A consent-issued ABSA_ACCESS_TOKEN authorises reads without
    client_credentials — the Absa Access PSU grant is exercised through a
    stored token, not through _authenticate()."""
    monkeypatch.setenv("ABSA_ACCESS_TOKEN", "consent-issued-token")
    connector._client_id = "PENDING"
    connector._client_secret = "PENDING"

    def fail_auth():  # must never be called — consent token bypasses OAuth
        raise AssertionError("_authenticate called despite ABSA_ACCESS_TOKEN")

    monkeypatch.setattr(connector, "_authenticate", fail_auth)
    seen_tokens = []

    def fake_get(url, token="", timeout=15):
        seen_tokens.append(token)
        if url.endswith("/balance"):
            return {
                "ok": True,
                "status_code": 200,
                "body": {"data": {"currentBalance": "250.00", "currency": "ZAR"}},
            }
        return {"ok": True, "status_code": 200, "body": {"data": {"transactions": []}}}

    monkeypatch.setattr(connector, "_http_get", fake_get)

    statement = connector.fetch_statement("4121771463")
    assert statement.closing_balance is not None
    assert seen_tokens and all(t == "consent-issued-token" for t in seen_tokens)


def test_fetch_statement_rejects_placeholder_consent_token(
    connector: ABSAConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A placeholder ABSA_ACCESS_TOKEN must not be sent to the bank."""
    monkeypatch.setenv("ABSA_ACCESS_TOKEN", "PENDING")
    connector._client_id = "PENDING"
    connector._client_secret = "PENDING"

    with pytest.raises(NotImplementedError):
        connector.fetch_statement("4121771463")
