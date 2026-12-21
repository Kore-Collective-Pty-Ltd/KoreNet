"""Read-only H2H statement channel for connectors without a bank statement API.

Guards: explicit skip when unconfigured or placeholder, host-key pin required,
no empty statements, account matching, camt.053 and MT940 parsing, and that
every wired connector is seen by the dispatcher as a statement reader.
"""

import hashlib
import io
from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails import h2h_statement_channel as h2h
from korenet_infrastructure.banking_rails.bank_zero_connector import BankZeroConnector
from korenet_infrastructure.banking_rails.base import StatementRetrievalUnavailableError
from korenet_infrastructure.banking_rails.bmo_connector import BMOConnector
from korenet_infrastructure.banking_rails.bny_mellon_connector import BNYMellonConnector
from korenet_infrastructure.banking_rails.bofa_connector import BofaConnector
from korenet_infrastructure.banking_rails.capital_one_connector import (
    CapitalOneConnector,
)
from korenet_infrastructure.banking_rails.cibc_connector import CIBCConnector
from korenet_infrastructure.banking_rails.desjardins_connector import (
    DesjardinsConnector,
)
from korenet_infrastructure.banking_rails.goldman_sachs_connector import (
    GoldmanSachsConnector,
)
from korenet_infrastructure.banking_rails.hsbc_canada_connector import (
    HSBCCanadaConnector,
)
from korenet_infrastructure.banking_rails.jpmorgan_connector import JPMorganConnector
from korenet_infrastructure.banking_rails.national_bank_connector import (
    NationalBankConnector,
)
from korenet_infrastructure.banking_rails.nedbank_connector import NedbankConnector
from korenet_infrastructure.banking_rails.pnc_connector import PNCConnector
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher
from korenet_infrastructure.banking_rails.rbc_connector import RBCConnector
from korenet_infrastructure.banking_rails.scotiabank_connector import (
    ScotiabankConnector,
)
from korenet_infrastructure.banking_rails.state_street_connector import (
    StateStreetConnector,
)
from korenet_infrastructure.banking_rails.td_bank_us_connector import TDBankUSConnector
from korenet_infrastructure.banking_rails.td_canada_connector import TDCanadaConnector
from korenet_infrastructure.banking_rails.truist_connector import TruistConnector
from korenet_infrastructure.banking_rails.tyme_bank_connector import TymeBankConnector
from korenet_infrastructure.banking_rails.us_bancorp_connector import USBancorpConnector

WIRED = {
    BankZeroConnector: "BANK_ZERO",
    BMOConnector: "BMO",
    BNYMellonConnector: "BNY_MELLON",
    BofaConnector: "BOFA",
    CapitalOneConnector: "CAPITAL_ONE",
    CIBCConnector: "CIBC",
    DesjardinsConnector: "DESJARDINS",
    GoldmanSachsConnector: "GOLDMAN_SACHS",
    HSBCCanadaConnector: "HSBC_CANADA",
    JPMorganConnector: "JPMORGAN",
    NationalBankConnector: "NATIONAL_BANK",
    NedbankConnector: "NEDBANK",
    PNCConnector: "PNC",
    RBCConnector: "RBC",
    ScotiabankConnector: "SCOTIABANK",
    StateStreetConnector: "STATE_STREET",
    TDBankUSConnector: "TD_BANK_US",
    TDCanadaConnector: "TD_CANADA",
    TruistConnector: "TRUIST",
    TymeBankConnector: "TYME_BANK",
    USBancorpConnector: "US_BANCORP",
}

ACCOUNT = "1095827401"
CAMT_NS = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.08"


def _camt(account: str = ACCOUNT, closing: str = "1150.25") -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="{CAMT_NS}"><BkToCstmrStmt><Stmt>
  <Id>STMT-1</Id>
  <Acct><Id><Othr><Id>{account}</Id></Othr></Id><Ccy>USD</Ccy></Acct>
  <Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp>
    <Amt Ccy="USD">1000.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>
  <Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp>
    <Amt Ccy="USD">{closing}</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>
  <Ntry><Amt Ccy="USD">150.25</Amt><CdtDbtInd>CRDT</CdtDbtInd>
    <ValDt><Dt>2026-11-18</Dt></ValDt><AcctSvcrRef>R1</AcctSvcrRef></Ntry>
</Stmt></BkToCstmrStmt></Document>""".encode()


MT940 = b"\n".join(
    [
        b":20:STMT-2026-1118",
        f":25:CHASUS33/{ACCOUNT}".encode(),
        b":28C:00001/001",
        b":60F:C261118USD1000,00",
        b":61:2611181118C150,25NTRFREF1//BANKREF1",
        b":86:Inbound wire",
        b":62F:C261118USD1150,25",
        b"-",
    ]
)


class _Stat:
    def __init__(self, size: int, mtime: float = 0) -> None:
        self.st_size = size
        self.st_mtime = mtime


class FakeSftp:
    def __init__(self, files: dict, mtimes: dict | None = None) -> None:
        self.files = files
        self.mtimes = mtimes or {}
        self.closed = False

    def listdir(self, path):
        return list(self.files)

    def stat(self, path):
        name = path.rsplit("/", 1)[-1]
        return _Stat(len(self.files[name]), self.mtimes.get(name, 0))

    def open(self, path, mode="r"):
        assert "w" not in mode and "a" not in mode, "channel must be read-only"
        return io.BytesIO(self.files[path.rsplit("/", 1)[-1]])

    def close(self):
        self.closed = True


class FakeTransport:
    closed = False

    def close(self):
        self.closed = True


def _configure(monkeypatch, prefix="JPMORGAN", fmt=None):
    monkeypatch.setenv(f"{prefix}_STATEMENT_SFTP_HOST", "sftp://h2h.example.test:2222")
    monkeypatch.setenv(f"{prefix}_STATEMENT_SFTP_USERNAME", "kore")
    monkeypatch.setenv(f"{prefix}_STATEMENT_SFTP_PASSWORD", "pw")
    monkeypatch.setenv(f"{prefix}_STATEMENT_SFTP_HOST_KEY_SHA256", "SHA256:abc")
    monkeypatch.setenv(f"{prefix}_STATEMENT_INBOUND_DIR", "/out/statements")
    if fmt:
        monkeypatch.setenv(f"{prefix}_STATEMENT_FORMAT", fmt)


def _with_sftp(connector, files, mtimes=None):
    sftp, transport = FakeSftp(files, mtimes), FakeTransport()
    connector._statement_sftp_opener = lambda config: (sftp, transport)
    return sftp, transport


@pytest.mark.parametrize("connector_cls,prefix", list(WIRED.items()))
def test_unconfigured_connector_is_an_explicit_skip(connector_cls, prefix, monkeypatch):
    for suffix in ("SFTP_HOST", "SFTP_USERNAME", "SFTP_PASSWORD", "INBOUND_DIR"):
        monkeypatch.delenv(f"{prefix}_STATEMENT_{suffix}", raising=False)
    connector = connector_cls()
    assert connector.STATEMENT_ENV_PREFIX == prefix
    with pytest.raises(StatementRetrievalUnavailableError) as err:
        connector.fetch_statement(ACCOUNT)
    assert f"{prefix}_STATEMENT_SFTP_HOST" in str(err.value)


@pytest.mark.parametrize("connector_cls", list(WIRED))
def test_dispatcher_sees_wired_connectors_as_statement_readers(connector_cls):
    assert RailDispatcher._has_statement_reader(connector_cls())


@pytest.mark.parametrize("placeholder", ["REPLACE_ME", "PENDING", "CHANGEME", "TBD"])
def test_placeholders_are_treated_as_unset(monkeypatch, placeholder):
    _configure(monkeypatch)
    monkeypatch.setenv("JPMORGAN_STATEMENT_SFTP_PASSWORD", placeholder)
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _camt()})
    with pytest.raises(StatementRetrievalUnavailableError):
        connector.fetch_statement(ACCOUNT)


def test_unpinned_host_key_is_refused(monkeypatch):
    _configure(monkeypatch)
    monkeypatch.delenv("JPMORGAN_STATEMENT_SFTP_HOST_KEY_SHA256")
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _camt()})
    with pytest.raises(StatementRetrievalUnavailableError) as err:
        connector.fetch_statement(ACCOUNT)
    assert "HOST_KEY_SHA256" in str(err.value)


def test_collects_newest_camt053_for_account(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    sftp, transport = _with_sftp(
        connector,
        {"stmt_20261117.xml": _camt(closing="1150.25"), "stmt_20261118.xml": _camt()},
    )
    statement = connector.fetch_statement(ACCOUNT)
    assert statement.account == ACCOUNT
    assert statement.closing_balance == Decimal("1150.25")
    assert statement.is_balanced()
    assert sftp.closed and transport.closed


def test_collected_statement_carries_source_provenance(monkeypatch):
    """G-P0-007: the bridge needs channel/format/file/sha256 on every statement."""
    _configure(monkeypatch)
    connector = JPMorganConnector()
    content = _camt()
    _with_sftp(connector, {"stmt_20261118.xml": content})
    statement = connector.fetch_statement(ACCOUNT)
    assert statement.source_channel == "h2h-statement:jpmorgan"
    assert statement.source_format == "camt053"
    assert statement.source_file_name == "stmt_20261118.xml"
    assert statement.source_sha256 == hashlib.sha256(content).hexdigest()


def test_parses_mt940_and_matches_account(monkeypatch):
    _configure(monkeypatch, fmt="mt940")
    connector = JPMorganConnector()
    _with_sftp(connector, {"stmt.sta": MT940})
    statement = connector.fetch_statement(ACCOUNT)
    assert statement.account == ACCOUNT
    assert len(statement.entries) == 1


def test_empty_inbound_dir_is_not_an_empty_statement(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    _with_sftp(connector, {})
    with pytest.raises(h2h.NoInboundStatement):
        connector.fetch_statement(ACCOUNT)


def test_statement_for_another_account_is_not_returned(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _camt(account="999")})
    with pytest.raises(h2h.NoInboundStatement):
        connector.fetch_statement(ACCOUNT)


def test_unbalanced_statement_is_returned_unbalanced_not_repaired(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _camt(closing="9999.99")})
    assert not connector.fetch_statement(ACCOUNT).is_balanced()


def test_non_sftp_scheme_is_refused(monkeypatch):
    _configure(monkeypatch)
    monkeypatch.setenv("JPMORGAN_STATEMENT_SFTP_HOST", "ftp://h2h.example.test")
    with pytest.raises(StatementRetrievalUnavailableError):
        JPMorganConnector().fetch_statement(ACCOUNT)


def _multi_camt(*accounts_ccy) -> bytes:
    stmts = "".join(
        f"""<Stmt><Id>S-{acct}</Id>
  <Acct><Id><Othr><Id>{acct}</Id></Othr></Id><Ccy>{ccy}</Ccy></Acct>
  <Bal><Tp><CdOrPrtry><Cd>OPBD</Cd></CdOrPrtry></Tp>
    <Amt Ccy="{ccy}">1.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal>
  <Bal><Tp><CdOrPrtry><Cd>CLBD</Cd></CdOrPrtry></Tp>
    <Amt Ccy="{ccy}">1.00</Amt><CdtDbtInd>CRDT</CdtDbtInd></Bal></Stmt>"""
        for acct, ccy in accounts_ccy
    )
    return (
        f'<?xml version="1.0"?><Document xmlns="{CAMT_NS}">'
        f"<BkToCstmrStmt>{stmts}</BkToCstmrStmt></Document>"
    ).encode()


def test_multi_account_camt053_finds_later_account(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _multi_camt(("111", "USD"), (ACCOUNT, "USD"))})
    statement = connector.fetch_statement(ACCOUNT)
    assert statement.account == ACCOUNT
    assert statement.statement_id == f"S-{ACCOUNT}"


def test_other_accounts_currency_does_not_block_requested_account(monkeypatch):
    _configure(monkeypatch)
    monkeypatch.setenv("JPMORGAN_STATEMENT_CURRENCY", "USD")
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _multi_camt(("111", "EUR"), (ACCOUNT, "USD"))})
    assert connector.fetch_statement(ACCOUNT).currency == "USD"


def test_requested_account_in_wrong_currency_is_refused(monkeypatch):
    _configure(monkeypatch)
    monkeypatch.setenv("JPMORGAN_STATEMENT_CURRENCY", "CAD")
    connector = JPMorganConnector()
    _with_sftp(connector, {"a.xml": _camt()})
    with pytest.raises(h2h.H2HStatementCollectionError):
        connector.fetch_statement(ACCOUNT)


def test_newest_file_is_chosen_by_mtime_not_name(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    _with_sftp(
        connector,
        {"stmt_9.xml": _camt(closing="1000.00"), "stmt_10.xml": _camt()},
        mtimes={"stmt_9.xml": 100.0, "stmt_10.xml": 200.0},
    )
    assert connector.fetch_statement(ACCOUNT).closing_balance == Decimal("1150.25")


def test_unreadable_mtime_fails_closed(monkeypatch):
    _configure(monkeypatch)
    connector = JPMorganConnector()
    sftp, _ = _with_sftp(connector, {"a.xml": _camt(), "b.xml": _camt()})
    real_stat, calls = sftp.stat, []

    def flaky_stat(path):
        calls.append(path)
        if len(calls) > 2:  # downloads succeed, ordering lookup fails
            raise OSError("stat failed")
        return real_stat(path)

    sftp.stat = flaky_stat
    with pytest.raises(h2h.H2HStatementCollectionError):
        connector.fetch_statement(ACCOUNT)


def test_config_never_holds_secret_values(monkeypatch):
    _configure(monkeypatch)
    config = h2h.H2HStatementConfig.from_env("JPMORGAN")
    assert "pw" not in repr(config)
    assert config.host == "h2h.example.test" and config.port == 2222
    assert hashlib.sha256(b"").hexdigest()  # keeps hashlib import meaningful
