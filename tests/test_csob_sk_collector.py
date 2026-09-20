"""Guards for ČSOB SK inbound collection: pinned host key, no remote mutation,
no silent empty result, partial uploads refused."""

import hashlib

import pytest

from korenet_infrastructure.banking_rails.csob_sk_collector import (
    MAX_FILE_BYTES,
    CollectionError,
    CsobSkSftpCollector,
    HostKeyMismatch,
    host_key_fingerprint,
    select_files,
    verify_host_key,
)
from korenet_infrastructure.banking_rails.csob_sk_connector import (
    CsobSkConfigurationError,
    CsobSkH2HConfig,
)

ORIGINATOR_IBAN = "SK3112000000198742637541"
KEY_BYTES = b"ssh-ed25519-wire-format-key-material"
PIN = "SHA256:" + host_key_fingerprint(KEY_BYTES)


def _config(**overrides) -> CsobSkH2HConfig:
    base = dict(
        sftp_host="h2h.example.invalid",
        sftp_port=50000,
        sftp_username="svc",
        host_key_sha256=PIN,
        outbound_dir="/multicash/outbound",
        inbound_dir="/multicash/inbound",
        ack_dir="/multicash/ack",
        originator_iban=ORIGINATOR_IBAN,
        originator_name="Kore Collective Pty Ltd",
        private_key_present=False,
        password_present=True,
        enabled=True,
    )
    base.update(overrides)
    return CsobSkH2HConfig(**base)


class _Handle:
    def __init__(self, data: bytes):
        self._data = data

    def read(self) -> bytes:
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _Stat:
    def __init__(self, size: int):
        self.st_size = size


class FakeSftp:
    """Read-only double. Any write attempt fails the test loudly."""

    def __init__(self, files: dict, *, listdir_raises=False, short_read=False):
        self._files = files
        self._listdir_raises = listdir_raises
        self._short_read = short_read
        self.mutations = []

    def listdir(self, path):
        if self._listdir_raises:
            raise OSError("permission denied")
        return [n for (d, n) in self._files if d == path]

    def stat(self, path):
        d, n = path.rsplit("/", 1)
        data = self._files[(d, n)]
        return _Stat(len(data) + (10 if self._short_read else 0))

    def open(self, path, mode="r"):
        d, n = path.rsplit("/", 1)
        return _Handle(self._files[(d, n)])

    # Any of these being called is a bug — collection must never mutate.
    def remove(self, path):
        self.mutations.append(("remove", path))

    def rename(self, a, b):
        self.mutations.append(("rename", a, b))

    def put(self, a, b):
        self.mutations.append(("put", a, b))


IN = "/multicash/inbound"
ACK = "/multicash/ack"


def _collector(files, **kw):
    fake = FakeSftp(files, **kw)
    return CsobSkSftpCollector(_config(), fake), fake


# ---------------------------------------------------------------- host key pin


def test_matching_host_key_is_accepted():
    assert verify_host_key(PIN, KEY_BYTES) == host_key_fingerprint(KEY_BYTES)


def test_host_key_mismatch_is_refused():
    with pytest.raises(HostKeyMismatch, match="mismatch"):
        verify_host_key(PIN, b"a-different-server-key")


def test_absent_pin_is_a_configuration_error_not_an_implicit_allow():
    with pytest.raises(CsobSkConfigurationError):
        verify_host_key("", KEY_BYTES)


def test_pin_accepts_prefixed_and_unprefixed_forms():
    bare = host_key_fingerprint(KEY_BYTES)
    assert verify_host_key(bare, KEY_BYTES) == bare
    assert verify_host_key(f"SHA256:{bare}", KEY_BYTES) == bare


# ------------------------------------------------------------- file selection


def test_partial_uploads_and_dotfiles_are_ignored():
    names = [
        "stmt-1.xml",
        "stmt-2.xml.tmp",
        "stmt-3.xml.part",
        ".hidden.xml",
        "notes.txt",
    ]
    assert select_files(names, ("*.xml",)) == ("stmt-1.xml",)


def test_selection_is_deterministic():
    names = ["b.xml", "a.xml", "c.xml"]
    assert select_files(names, ("*.xml",)) == ("a.xml", "b.xml", "c.xml")


# ------------------------------------------------------------------ collection


def test_statements_are_downloaded_with_their_hash():
    body = b"<Document>camt053</Document>"
    collector, _ = _collector({(IN, "stmt.xml"): body})
    files = collector.collect_statements()
    assert len(files) == 1
    assert files[0].content == body
    assert files[0].sha256 == hashlib.sha256(body).hexdigest()
    assert files[0].remote_path == f"{IN}/stmt.xml"


def test_collection_never_mutates_the_bank_server():
    collector, fake = _collector({(IN, "stmt.xml"): b"<x/>"})
    collector.collect_statements()
    assert fake.mutations == []


def test_empty_directory_returns_empty_not_an_error():
    collector, _ = _collector({})
    assert collector.collect_statements() == ()


def test_unreadable_directory_raises_rather_than_reporting_nothing():
    collector, _ = _collector({}, listdir_raises=True)
    with pytest.raises(CollectionError, match="cannot list"):
        collector.collect_statements()


def test_short_read_is_treated_as_a_partial_upload():
    collector, _ = _collector({(IN, "stmt.xml"): b"<x/>"}, short_read=True)
    with pytest.raises(CollectionError, match="short read"):
        collector.collect_statements()


def test_status_reports_come_from_the_ack_directory():
    collector, _ = _collector({(ACK, "pain.002-1.xml"): b"<status/>"})
    files = collector.collect_status_reports()
    assert len(files) == 1
    assert files[0].remote_path == f"{ACK}/pain.002-1.xml"


def test_unconfigured_directory_is_refused_rather_than_guessed():
    fake = FakeSftp({})
    collector = CsobSkSftpCollector(_config(inbound_dir=""), fake)
    with pytest.raises(CsobSkConfigurationError, match="refusing to guess"):
        collector.collect_statements()


def test_oversize_file_is_refused():
    class Huge(FakeSftp):
        def stat(self, path):
            return _Stat(MAX_FILE_BYTES + 1)

    collector = CsobSkSftpCollector(_config(), Huge({(IN, "stmt.xml"): b"x"}))
    with pytest.raises(CollectionError, match="above the"):
        collector.collect_statements()
