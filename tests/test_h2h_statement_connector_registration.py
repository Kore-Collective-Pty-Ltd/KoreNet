"""H2H statement readers are registered for pulls and fail closed without bank-issued SFTP config."""

import pytest

from korenet_infrastructure.banking_rails.base import StatementRetrievalUnavailableError
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

H2H_BANKS = {"NEDSZAJJ": "NEDBANK", "CBZAZAJJ": "TYME_BANK", "ZERMZAJJ": "BANK_ZERO"}


@pytest.fixture
def no_h2h_env(monkeypatch):
    import os

    for key in list(os.environ):
        if any(
            key.startswith(f"{prefix}_STATEMENT_SFTP_") for prefix in H2H_BANKS.values()
        ):
            monkeypatch.delenv(key)


def test_h2h_statement_readers_are_registered(no_h2h_env):
    dispatcher = RailDispatcher()
    registered = dispatcher.ensure_statement_connectors()
    for bic in H2H_BANKS:
        assert bic in registered
        assert dispatcher.get_connector(bic).bic == bic


@pytest.mark.parametrize("bic,prefix", sorted(H2H_BANKS.items()))
def test_unconfigured_h2h_reader_fails_closed(no_h2h_env, bic, prefix):
    dispatcher = RailDispatcher()
    dispatcher.ensure_statement_connectors()
    with pytest.raises(
        StatementRetrievalUnavailableError, match=f"{prefix}_STATEMENT_SFTP_HOST"
    ):
        dispatcher.get_connector(bic).fetch_statement("0000000000")


def test_unconfigured_h2h_pull_is_skipped_not_errored(no_h2h_env):
    dispatcher = RailDispatcher()
    dispatcher.ensure_statement_connectors()
    results, skipped, errors = dispatcher.pull_and_ingest_accounts(
        [(bic, "0000000000", f"ws-d-{bic.lower()}") for bic in H2H_BANKS],
        since="2026-11-01",
        until="2026-11-02",
    )
    assert results == []
    assert set(skipped) == {f"ws-d-{bic.lower()}" for bic in H2H_BANKS}
    assert errors == {}
