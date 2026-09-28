"""Capitec (CABLZAJJ) statement pull behavior.

The connector must fail closed — an explicit skip via NotImplementedError —
whenever credentials are missing or still Key Vault placeholders. It must never
attempt OAuth with placeholder material, and must surface HTTP failures as
errors (not skips) so the puller records them.
"""

import pytest

from korenet_infrastructure.banking_rails.capitec_connector import CapitecConnector


@pytest.fixture()
def connector() -> CapitecConnector:
    return CapitecConnector()


def test_fetch_statement_skips_without_credentials(
    connector: CapitecConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CAPITEC_CLIENT_ID", raising=False)
    monkeypatch.delenv("CAPITEC_CLIENT_SECRET", raising=False)

    with pytest.raises(NotImplementedError):
        connector.fetch_statement("1560706447")


@pytest.mark.parametrize("placeholder", ["REPLACE_ME", "PENDING", "CHANGEME", "TBD"])
def test_fetch_statement_treats_placeholders_as_unset(
    connector: CapitecConnector, monkeypatch: pytest.MonkeyPatch, placeholder: str
) -> None:
    """A Key Vault placeholder must not trigger a live OAuth attempt."""
    monkeypatch.setenv("CAPITEC_CLIENT_ID", placeholder)
    monkeypatch.setenv("CAPITEC_CLIENT_SECRET", placeholder)

    with pytest.raises(NotImplementedError):
        connector.fetch_statement("1560706447")


def test_fetch_statement_http_failure_raises_connection_error(
    connector: CapitecConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CAPITEC_CLIENT_ID", "real-client-id")
    monkeypatch.setenv("CAPITEC_CLIENT_SECRET", "real-client-secret")

    monkeypatch.setattr(connector, "connect", lambda credentials: True)
    connector._connected = True
    connector._oauth_token = "token"
    connector._token_expiry = None
    monkeypatch.setattr(
        connector, "_http_get", lambda url, token="", timeout=15: {
            "ok": False,
            "status_code": 503,
            "body": "upstream unavailable",
        }
    )

    with pytest.raises(ConnectionError):
        connector.fetch_statement("1560706447")


def test_fetch_statement_returns_normalized_statement(
    connector: CapitecConnector, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CAPITEC_CLIENT_ID", "real-client-id")
    monkeypatch.setenv("CAPITEC_CLIENT_SECRET", "real-client-secret")

    captured = {}

    def fake_connect(credentials):
        captured["credentials"] = credentials
        connector._oauth_token = "token"
        return True

    def fake_get(url, token="", timeout=15):
        captured["url"] = url
        return {
            "ok": True,
            "status_code": 200,
            "body": {
                "openingBalance": "100.00",
                "closingBalance": "250.00",
                "transactions": [
                    {
                        "reference": "REF-1",
                        "amount": "150.00",
                        "creditDebitIndicator": "CRDT",
                        "valueDate": "2026-09-28",
                        "counterparty": "Standard Bank",
                    }
                ],
            },
        }

    monkeypatch.setattr(connector, "connect", fake_connect)
    monkeypatch.setattr(connector, "_http_get", fake_get)

    statement = connector.fetch_statement(
        "1560706447", since="2026-09-27T00:00:00Z", until="2026-09-28T00:00:00Z"
    )

    assert statement.account == "1560706447"
    assert statement.currency == "ZAR"
    assert str(statement.opening_balance) == "100.00"
    assert str(statement.closing_balance) == "250.00"
    assert len(statement.entries) == 1
    assert statement.entries[0].side == "CREDIT"
    assert "accounts/1560706447/statement" in captured["url"]
    assert "fromDate=2026-09-27" in captured["url"]
