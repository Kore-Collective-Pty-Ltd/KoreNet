"""Standard Bank collector guards: no guessed endpoint, pinned host key,
no anonymous auth, and a partial upload is never a complete statement."""

import pytest

from korenet_infrastructure.banking_rails.csob_sk_collector import (
    CollectionError,
    HostKeyMismatch,
    verify_host_key,
)
from korenet_infrastructure.banking_rails.standard_bank_collector import (
    STANDARD_BANK_BIC,
    STANDARD_BANK_CURRENCY,
    StandardBankCollector,
    StandardBankCollectorConfig,
    StandardBankConfigurationError,
)

PIN = "SHA256:" + "A" * 43


def _config(**overrides) -> StandardBankCollectorConfig:
    base = dict(
        sftp_host="h2h.bank-issued-host.invalid",
        sftp_port=22,
        sftp_username="korenet-svc",
        host_key_sha256=PIN,
        inbound_dir="/In",
        ack_dir="/Ack",
        account_identifier="0123456789",
        account_name="Kore Collective Pty Ltd",
        password_present=True,
        private_key_present=False,
        enabled=True,
    )
    base.update(overrides)
    return StandardBankCollectorConfig(**base)


class _Handle:
    def __init__(self, data):
        self._data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return self._data


class _Sftp:
    def __init__(self, files):
        self._files = files

    def listdir(self, path):
        return list(self._files)

    def stat(self, path):
        name = path.rsplit("/", 1)[-1]
        return type("S", (), {"st_size": len(self._files[name])})()

    def open(self, path, mode="r"):
        return _Handle(self._files[path.rsplit("/", 1)[-1]])


def test_bic_and_currency_are_the_sa_entity():
    assert STANDARD_BANK_BIC == "SBZAZAJJ"
    assert STANDARD_BANK_CURRENCY == "ZAR"


def test_incomplete_config_fails_closed_reporting_names_only():
    cfg = _config(sftp_host="", password_present=False, private_key_present=False)
    missing = cfg.missing_fields()
    assert "STANDARD_BANK_SFTP_HOST" in missing
    assert "STANDARD_BANK_SFTP_PRIVATE_KEY|STANDARD_BANK_SFTP_PASSWORD" in missing
    with pytest.raises(StandardBankConfigurationError):
        cfg.validate()


def test_a_korenet_host_is_refused_as_the_bank_endpoint():
    # Every real SB host is NXDOMAIN; the only ones that resolve are our own
    # ingress. Collecting from ourselves would fake a working bank rail.
    for host in (
        "standardbank.korenet.cloud",
        "standardbank.edge.korenet.cloud",
        "STANDARDBANK.BANK.KORENET.CLOUD",
    ):
        with pytest.raises(StandardBankConfigurationError, match="KoreNet host"):
            _config(sftp_host=host).validate()


def test_a_genuine_bank_host_validates():
    _config().validate()


def test_either_credential_satisfies_but_neither_does_not():
    _config(password_present=True, private_key_present=False).validate()
    _config(password_present=False, private_key_present=True).validate()
    with pytest.raises(StandardBankConfigurationError):
        _config(password_present=False, private_key_present=False).validate()


def test_missing_host_key_pin_is_refused():
    with pytest.raises(StandardBankConfigurationError):
        _config(host_key_sha256="").validate()


def test_host_key_mismatch_refuses_the_session():
    with pytest.raises(HostKeyMismatch):
        verify_host_key(PIN, b"a-different-server-key")


def test_collects_only_statement_shaped_files():
    files = {
        "STATEMENT_20260921.sta": b":20:STMT\r\n",
        "account.940": b":20:X\r\n",
        "camt.053_20260921.xml": b"<Document/>",
        "readme.txt": b"ignore me",
        "archive.zip": b"PK",
    }
    collector = StandardBankCollector(_config(), _Sftp(files))
    collected = collector.collect_statements()
    names = sorted(f.name for f in collected)
    assert names == ["STATEMENT_20260921.sta", "account.940", "camt.053_20260921.xml"]
    assert all(f.sha256 and f.size == len(files[f.name]) for f in collected)


def test_status_reports_are_collected_from_the_ack_directory():
    files = {"reply.pain.002.xml": b"<Document/>", "note.txt": b"x"}
    collector = StandardBankCollector(_config(), _Sftp(files))
    assert [f.name for f in collector.collect_status_reports()] == [
        "reply.pain.002.xml"
    ]


def test_partial_upload_is_not_presented_as_a_complete_file():
    class _ShortSftp(_Sftp):
        def stat(self, path):
            return type("S", (), {"st_size": 9999})()

    collector = StandardBankCollector(_config(), _ShortSftp({"a.940": b"short"}))
    with pytest.raises(CollectionError, match="short read"):
        collector.collect_statements()


def test_unconfigured_directory_is_not_guessed():
    collector = StandardBankCollector(_config(inbound_dir=""), _Sftp({}))
    with pytest.raises(StandardBankConfigurationError, match="refusing to guess"):
        collector.collect_statements()


def test_redacted_config_carries_no_credential_material():
    redacted = _config().redacted()
    serialised = repr(redacted)
    assert PIN not in serialised
    assert "0123456789" not in serialised
    assert redacted["accountSuffix"] == "6789"
    assert redacted["hostKeyPinned"] is True
