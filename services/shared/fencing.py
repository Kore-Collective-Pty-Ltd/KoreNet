"""Leader election, fencing tokens and submission journals for stateful services.

KoreNet stateful and signing workloads are moving from single-replica to
scaled-up deployments. This module provides the three primitives those
workloads need BEFORE a second replica is scheduled:

  * ``LeaseStore`` / ``LeaderElector`` — a single-writer lease with a
    monotonically increasing ``epoch`` fencing token. Only the holder of the
    current epoch may perform leader-only work (sweep loops, convergence
    cycles, machine signing). A stale holder that lost the lease is fenced:
    every gated call re-checks the token, so a partitioned or suspended
    replica cannot continue to sign or originate work.

  * ``SubmissionJournal`` — the dedupe boundary for external legs
    (on-chain calls, bank submissions). The journal records INTENT before
    any external call, SUBMITTED with the submission reference the instant
    the leg is dispatched, and CONFIRMED/FAILED with the outcome. On retry
    — including after a crash mid-flight — ``begin`` returns the original
    record so the caller checks the ORIGINAL execution instead of
    resubmitting. This is what makes "did it go through?" recoverable
    instead of a double-execution risk.

  * ``REQUIRES_SINGLE_ACTIVE_LEADER`` — the manifest/doc annotation for
    workloads that still assume singleton. Marking the posture explicitly
    is the contract: scaling past one replica is unsafe until the workload
    elects a leader or partitions its state.

Store backends (choose per environment, same interface):

  * ``FileLeaseStore`` / ``FileSubmissionJournal`` — atomic JSON files with
    cross-process locking. Suitable for dev/test and for a shared volume
    (Azure Files PVC). Each lease/journal record is its own file; the
    write path is tmp-file + fsync + ``os.replace``.
  * ``SqlLeaseStore`` / ``SqlSubmissionJournal`` — SQL Server via
    ``KORENET_SQL_CONNECTION_STRING`` (ADO.NET-style strings are
    normalised to ODBC exactly as ``sql_event_store`` does). Conditional
    UPDATEs make the epoch check atomic — the database is the fence.

A workload that cannot resolve a lease store must FAIL CLOSED for
leader-only work, not silently proceed — pass ``fail_closed=True`` to
``elector_from_env`` to get that behaviour explicitly.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import socket
import struct
import tempfile
import threading
import time
import uuid
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

log = logging.getLogger(__name__)

# Deployment posture annotation for manifests and docs. A workload that still
# assumes a singleton MUST carry this marker until it elects a leader or
# partitions its state — scaling past one replica is the failure mode this
# module exists to prevent.
REQUIRES_SINGLE_ACTIVE_LEADER = "requires: single-active-leader"


class FencingError(RuntimeError):
    """Base error for leader-election / fencing failures."""


class NotLeaderError(FencingError):
    """Raised when leader-only work is attempted without a valid lease."""


class LeaseStoreUnavailable(FencingError):
    """Raised when no lease backend can be resolved (fail-closed posture)."""


class JournalConflictError(FencingError):
    """Raised when a journal key is re-used with a different payload."""


# --------------------------------------------------------------------------- util


def _utc_now() -> float:
    return time.time()


def _iso(ts: Optional[float] = None) -> str:
    import datetime

    return datetime.datetime.fromtimestamp(
        ts if ts is not None else _utc_now(), tz=datetime.timezone.utc
    ).isoformat()


def _normalize_ado_to_odbc(dsn: str) -> str:
    """Translate ADO.NET-style attributes into ODBC Driver 18 equivalents.

    Mirrors ``sql_event_store._normalize_ado_to_odbc`` — duplicated here so
    this module stays self-contained for services that vendor it without
    the event store.
    """
    if not dsn:
        return dsn
    out = dsn
    out = re.sub(
        r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Service Principal\s*;",
        ";Authentication=ActiveDirectoryServicePrincipal;",
        out,
    )
    out = re.sub(
        r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Default\s*;",
        ";Authentication=ActiveDirectoryDefault;",
        out,
    )
    out = re.sub(r"(?i)(?:^|;)\s*User Id\s*=", ";UID=", out)
    out = re.sub(r"(?i)(?:^|;)\s*Password\s*=", ";PWD=", out)
    out = re.sub(
        r"(?i)(?:^|;)\s*Encrypt\s*=\s*(True|False)\s*;",
        lambda m: ";Encrypt=" + ("yes" if m.group(1).lower() == "true" else "no") + ";",
        out,
    )
    out = re.sub(
        r"(?i)(?:^|;)\s*TrustServerCertificate\s*=\s*(True|False)\s*;",
        lambda m: ";TrustServerCertificate="
        + ("yes" if m.group(1).lower() == "true" else "no")
        + ";",
        out,
    )
    out = re.sub(r"(?i)(?:^|;)\s*Server\s*=\s*tcp:", ";Server=", out)
    if not re.search(r"(?i)(?:^|;)\s*Driver\s*=", out):
        out = "Driver={ODBC Driver 18 for SQL Server};" + out.lstrip(";")
    return out


_SQL_TOKEN_SCOPE = "https://database.windows.net/.default"
_SQL_COPT_SS_ACCESS_TOKEN = 1256
_SQL_TOKEN_PROVIDER = None


class _SqlTokenProvider:
    def __init__(self) -> None:
        self._credential = None
        self._token_struct = b""
        self._expires_on = 0.0
        self._lock = threading.Lock()

    def token_struct(self) -> bytes:
        now = time.time()
        with self._lock:
            if self._token_struct and now < self._expires_on - 300:
                return self._token_struct
            if self._credential is None:
                from azure.identity import DefaultAzureCredential

                kwargs = (
                    {"exclude_environment_credential": True}
                    if os.environ.get("AZURE_FEDERATED_TOKEN_FILE")
                    else {}
                )
                self._credential = DefaultAzureCredential(**kwargs)
            token = self._credential.get_token(_SQL_TOKEN_SCOPE)
            raw = token.token.encode("utf-16-le")
            self._token_struct = struct.pack(f"<I{len(raw)}s", len(raw), raw)
            self._expires_on = float(token.expires_on)
            return self._token_struct


def _sql_token_provider() -> _SqlTokenProvider:
    global _SQL_TOKEN_PROVIDER
    if _SQL_TOKEN_PROVIDER is None:
        _SQL_TOKEN_PROVIDER = _SqlTokenProvider()
    return _SQL_TOKEN_PROVIDER


def _connection_parts(conn_string: str) -> Dict[str, str]:
    parts: Dict[str, str] = {}
    for item in conn_string.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        parts[key.strip().lower()] = value.strip()
    return parts


def _uses_entra_token(conn_string: str) -> bool:
    parts = _connection_parts(conn_string)
    auth = re.sub(r"[\s_-]+", "", parts.get("authentication", "").lower())
    trusted = parts.get("trusted_connection", "").strip().lower()
<<<<<<< origin/main
    if auth in {"activedirectorypassword", "sqlpassword"} or trusted in {"yes", "true", "1"}:
=======
    if auth in {"activedirectorypassword", "sqlpassword"} or trusted in {
        "yes",
        "true",
        "1",
    }:
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        return False
    return bool(auth) or not parts.get("uid")


def _without_driver_auth(conn_string: str) -> str:
    excluded = {"authentication", "uid", "user id", "pwd", "password"}
    return ";".join(
        item
        for item in conn_string.split(";")
<<<<<<< origin/main
        if item.strip()
        and item.split("=", 1)[0].strip().lower() not in excluded
=======
        if item.strip() and item.split("=", 1)[0].strip().lower() not in excluded
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    )


def _pyodbc_connect(conn_string: str, *, timeout: int, autocommit: bool):
    import pyodbc

    effective = conn_string
    attrs_before = None
    if _uses_entra_token(conn_string):
        try:
            attrs_before = {
                _SQL_COPT_SS_ACCESS_TOKEN: _sql_token_provider().token_struct()
            }
            effective = _without_driver_auth(conn_string)
        except Exception as exc:
            log.warning(
                "Entra SQL token acquisition failed; trying driver-native authentication: %s",
                type(exc).__name__,
            )
    kwargs = {"timeout": timeout, "autocommit": autocommit}
    if attrs_before is not None:
        kwargs["attrs_before"] = attrs_before
    return pyodbc.connect(effective, **kwargs)


def sql_dsn_from_env(env_var: str = "KORENET_SQL_CONNECTION_STRING") -> str:
    """Resolved ODBC DSN from the standard KoreNet SQL env var (empty = unset)."""
    return _normalize_ado_to_odbc(os.getenv(env_var, "").strip())


def default_holder(service: str) -> str:
    """Stable-ish holder identity: service@hostname/pid. Pod hostname works for
    Kubernetes because every pod gets a unique name."""
    return f"{service}@{socket.gethostname()}/{os.getpid()}"


# ------------------------------------------------------------------ file locking


@contextmanager
def _file_lock(lock_path: Path) -> Iterator[None]:
    """Cross-process advisory lock on a sidecar file.

    ``fcntl.flock`` on POSIX; ``msvcrt.locking`` on Windows. Threading locks
    only guard within one process — gunicorn/uvicorn multi-worker and
    multi-replica deployments need the OS-level lock. A missing directory is
    created; the lock file itself is never deleted (harmless sidecar).
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fh = open(lock_path, "a+b")
    try:
        if os.name == "nt":  # pragma: no cover - windows CI only
            import msvcrt

            fh.seek(0)
            while True:
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.01)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            if os.name == "nt":  # pragma: no cover
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        finally:
            fh.close()


def _atomic_write_json(path: Path, doc: Dict[str, Any]) -> None:
    """Write JSON via tmp file + fsync + os.replace — readers never see a tear."""
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".fencing-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, sort_keys=True, default=str)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except FileNotFoundError:
        return None


# ----------------------------------------------------------------------- leases


@dataclass
class LeaseRecord:
    """One fencing-token lease. ``epoch`` is the fencing token: it increments
    on every ownership change, so a stale holder presenting an old epoch is
    detectably fenced."""

    name: str
    holder: str
    epoch: int
    acquired_at: float
    expires_at: float

    def is_live(self, now: Optional[float] = None) -> bool:
        return self.expires_at > (now if now is not None else _utc_now())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "holder": self.holder,
            "epoch": self.epoch,
            "acquiredAt": _iso(self.acquired_at),
            "expiresAt": _iso(self.expires_at),
        }

    def _doc(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "holder": self.holder,
            "epoch": self.epoch,
            "acquired_at": self.acquired_at,
            "expires_at": self.expires_at,
        }

    @classmethod
    def _from_doc(cls, doc: Dict[str, Any]) -> "LeaseRecord":
        return cls(
            name=doc["name"],
            holder=doc["holder"],
            epoch=int(doc["epoch"]),
            acquired_at=float(doc["acquired_at"]),
            expires_at=float(doc["expires_at"]),
        )


class LeaseStore:
    """Backend contract for fencing-token leases."""

    def try_acquire(
        self, name: str, holder: str, ttl_s: float
    ) -> Optional[LeaseRecord]:
        """Acquire or renew-in-place ``name`` for ``holder``. Returns the
        lease (with its new epoch) on success, ``None`` when a different,
        live holder owns it."""
        raise NotImplementedError

    def renew(self, record: LeaseRecord, ttl_s: float) -> Optional[LeaseRecord]:
        """Extend ``record`` iff the stored epoch still equals the presented
        epoch — the fencing check. ``None`` means the lease was lost."""
        raise NotImplementedError

    def release(self, record: LeaseRecord) -> None:
        """Best-effort release; conditional on holder+epoch so a stale holder
        cannot delete a successor's lease."""
        raise NotImplementedError

    def current(self, name: str) -> Optional[LeaseRecord]:
        raise NotImplementedError


class FileLeaseStore(LeaseStore):
    """File-backed lease store — dev/test, or a shared volume (Azure Files
    PVC) for multi-replica leases without SQL."""

    def __init__(self, directory: str) -> None:
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._lock_file = self._dir / "leases.lock"

    def _path(self, name: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
        return self._dir / f"{safe}.lease.json"

    def try_acquire(
        self, name: str, holder: str, ttl_s: float
    ) -> Optional[LeaseRecord]:
        now = _utc_now()
        with _file_lock(self._lock_file):
            doc = _read_json(self._path(name))
            record = LeaseRecord._from_doc(doc) if doc else None
            if record and record.holder != holder and record.is_live(now):
                return None
            epoch = (record.epoch + 1) if record else 1
            lease = LeaseRecord(
                name=name,
                holder=holder,
                epoch=epoch,
                acquired_at=now,
                expires_at=now + ttl_s,
            )
            _atomic_write_json(self._path(name), lease._doc())
            return lease

    def renew(self, record: LeaseRecord, ttl_s: float) -> Optional[LeaseRecord]:
        now = _utc_now()
        with _file_lock(self._lock_file):
            doc = _read_json(self._path(record.name))
            stored = LeaseRecord._from_doc(doc) if doc else None
            # Fencing check: only the epoch holder may renew.
            if (
                stored is None
                or stored.holder != record.holder
                or stored.epoch != record.epoch
            ):
                return None
            renewed = LeaseRecord(
                name=record.name,
                holder=record.holder,
                epoch=record.epoch,
                acquired_at=record.acquired_at,
                expires_at=now + ttl_s,
            )
            _atomic_write_json(self._path(record.name), renewed._doc())
            return renewed

    def release(self, record: LeaseRecord) -> None:
        with _file_lock(self._lock_file):
            doc = _read_json(self._path(record.name))
            stored = LeaseRecord._from_doc(doc) if doc else None
            if (
                stored is None
                or stored.holder != record.holder
                or stored.epoch != record.epoch
            ):
                return
            try:
                self._path(record.name).unlink()
            except OSError:
                pass

    def current(self, name: str) -> Optional[LeaseRecord]:
        doc = _read_json(self._path(name))
        return LeaseRecord._from_doc(doc) if doc else None


# SQL Server type -155 (SQL_SS_TIMESTAMPOFFSET / DATETIMEOFFSET) is not decoded
# by pyodbc natively — without a converter every read of the lease/journal
# tables fails with "ODBC SQL type -155 is not yet supported", which silently
# breaks leader election (pcf-confirmation-watch incident 2026-12-07). Decode
# the 20-byte SS_TIMESTAMPOFFSET_STRUCT manually.
SQL_SS_TIMESTAMPOFFSET = -155


def _decode_datetimeoffset(value):
    import datetime
    import struct

    if value is None:
        return None
    year, month, day, hour, minute, second, fraction, tz_h, tz_m = struct.unpack(
        "<hHHHHHIhh", value
    )
    offset = datetime.timezone(datetime.timedelta(hours=tz_h, minutes=tz_m))
    return datetime.datetime(
        year, month, day, hour, minute, second, fraction // 1000, tzinfo=offset
    )


def _pyodbc_connect(dsn):
    import pyodbc

    # Azure SQL serverless resume + service-principal token roundtrips make
    # logins take 2-26s cold; a hardcoded 10s login timeout aborts mid-handshake
    # (HYT00) even though the server is healthy. Default to 30s, env-overridable.
    login_timeout = int(os.getenv("KORENET_SQL_LOGIN_TIMEOUT_S", "30"))
    connection = pyodbc.connect(dsn, timeout=login_timeout, autocommit=True)
    connection.add_output_converter(SQL_SS_TIMESTAMPOFFSET, _decode_datetimeoffset)
    return connection


class SqlLeaseStore(LeaseStore):
    """SQL Server lease store — the fence lives in the database.

    Table ``dbo.kore_leases`` is created on first use. The epoch is bumped
    only by the conditional UPDATE, so a racing acquirer cannot both take
    the lease and inherit the old fencing token.
    """

    TABLE = "dbo.kore_leases"

    def __init__(self, dsn: str, table: str = TABLE) -> None:
        self._dsn = _normalize_ado_to_odbc(dsn)
        if not self._dsn:
            raise LeaseStoreUnavailable("SQL lease store requires a DSN")
        self._table = table
        self._table_ready = False
        self._table_lock = threading.Lock()

    def _connect(self):
<<<<<<< origin/main
        return _pyodbc_connect(self._dsn)
=======
        return _pyodbc_connect(self._dsn, timeout=int(os.getenv("KORENET_SQL_LOGIN_TIMEOUT_S", "30")), autocommit=True)

    def _ensure_table_once(self) -> None:
        if self._table_ready:
            return
        with self._table_lock:
            if not self._table_ready:
                self._ensure_table()
                self._table_ready = True
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    def _ensure_table(self) -> None:
        ddl = f"""
        IF OBJECT_ID(N'{self._table}', N'U') IS NULL
        CREATE TABLE {self._table} (
            name NVARCHAR(200) NOT NULL PRIMARY KEY,
            holder NVARCHAR(300) NOT NULL,
            epoch BIGINT NOT NULL,
            acquired_at DATETIMEOFFSET NOT NULL,
            expires_at DATETIMEOFFSET NOT NULL
        );"""
        with closing(self._connect()) as connection:
            connection.execute(ddl)

    @staticmethod
    def _now_sql() -> str:
        return "SYSUTCDATETIME()"

    def _row_to_lease(self, row) -> LeaseRecord:
        import datetime

        def _ts(value) -> float:
            if isinstance(value, datetime.datetime):
                if value.tzinfo is None:
                    value = value.replace(tzinfo=datetime.timezone.utc)
                return value.timestamp()
            return float(value)

        return LeaseRecord(
            name=row[0],
            holder=row[1],
            epoch=int(row[2]),
            acquired_at=_ts(row[3]),
            expires_at=_ts(row[4]),
        )

    def try_acquire(
        self, name: str, holder: str, ttl_s: float
    ) -> Optional[LeaseRecord]:
        self._ensure_table_once()
        with closing(self._connect()) as connection:
            # Take over an absent/expired lease, or refresh our own — atomically.
            cursor = connection.execute(
                f"UPDATE {self._table} SET holder=?, epoch=epoch+1, "
                "acquired_at=SYSUTCDATETIME(), "
                "expires_at=DATEADD(second, ?, SYSUTCDATETIME()) "
                "OUTPUT inserted.epoch, CONVERT(datetime2, inserted.acquired_at), CONVERT(datetime2, inserted.expires_at) "
                "WHERE name=? AND (expires_at <= SYSUTCDATETIME() OR holder=?)",
                (holder, int(ttl_s), name, holder),
            )
            row = cursor.fetchone()
            if row is None:
                try:
                    connection.execute(
                        f"INSERT INTO {self._table} "
                        "(name, holder, epoch, acquired_at, expires_at) "
                        "VALUES (?, ?, 1, SYSUTCDATETIME(), "
                        "DATEADD(second, ?, SYSUTCDATETIME()))",
                        (name, holder, int(ttl_s)),
                    )
                except Exception:
                    return None  # lost the insert race — someone else leads
                return LeaseRecord(
                    name=name,
                    holder=holder,
                    epoch=1,
                    acquired_at=_utc_now(),
                    expires_at=_utc_now() + ttl_s,
                )
            return LeaseRecord(
                name=name,
                holder=holder,
                epoch=int(row[0]),
                acquired_at=_utc_now(),
                expires_at=_utc_now() + ttl_s,
            )

    def renew(self, record: LeaseRecord, ttl_s: float) -> Optional[LeaseRecord]:
        self._ensure_table_once()
        with closing(self._connect()) as connection:
            cursor = connection.execute(
                f"UPDATE {self._table} SET expires_at="
                "DATEADD(second, ?, SYSUTCDATETIME()) "
                "WHERE name=? AND holder=? AND epoch=?",
                (int(ttl_s), record.name, record.holder, record.epoch),
            )
            if cursor.rowcount != 1:
                return None  # fenced: epoch or holder changed under us
            return LeaseRecord(
                name=record.name,
                holder=record.holder,
                epoch=record.epoch,
                acquired_at=record.acquired_at,
                expires_at=_utc_now() + ttl_s,
            )

    def release(self, record: LeaseRecord) -> None:
        self._ensure_table_once()
        with closing(self._connect()) as connection:
            connection.execute(
                f"DELETE FROM {self._table} WHERE name=? AND holder=? AND epoch=?",
                (record.name, record.holder, record.epoch),
            )

    def current(self, name: str) -> Optional[LeaseRecord]:
        self._ensure_table_once()
        with closing(self._connect()) as connection:
            row = connection.execute(
                f"SELECT name, holder, epoch, CONVERT(datetime2, acquired_at), CONVERT(datetime2, expires_at) "
                f"FROM {self._table} WHERE name=?",
                (name,),
            ).fetchone()
        return self._row_to_lease(row) if row else None


class LeaderElector:
    """Single-writer leader election over a ``LeaseStore``.

    The elector is deliberately dumb: it acquires and renews a lease, and
    every gated operation should call ``require_leader`` (or check
    ``fencing_token``) at the moment of the privileged action — holding a
    lease at T0 proves nothing about T1.
    """

    def __init__(
        self,
        name: str,
        store: LeaseStore,
        holder: Optional[str] = None,
        ttl_s: float = 15.0,
    ) -> None:
        self._name = name
        self._store = store
        self._holder = holder or default_holder(name)
        self._ttl_s = ttl_s
        self._lease: Optional[LeaseRecord] = None
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return self._name

    @property
    def holder(self) -> str:
        return self._holder

    @property
    def fencing_token(self) -> int:
        """Current epoch, or 0 when not leader. Embed this in leader-signed
        artefacts so downstream can detect a stale writer."""
        with self._lock:
            return self._lease.epoch if self._lease else 0

    def acquire_or_renew(self) -> bool:
        """One tick of the election loop. True = we hold the lease now."""
        with self._lock:
            try:
                if self._lease is not None:
                    renewed = self._store.renew(self._lease, self._ttl_s)
                    if renewed is not None:
                        self._lease = renewed
                        return True
                    # Lost (or never committed) — try a fresh acquire below.
                    self._lease = None
                self._lease = self._store.try_acquire(
                    self._name, self._holder, self._ttl_s
                )
                return self._lease is not None
            except Exception as exc:
                log.warning("leader election tick failed for %s: %s", self._name, exc)
                return False

    def is_leader(self) -> bool:
        with self._lock:
            return self._lease is not None and self._lease.is_live()

    def require_leader(self) -> int:
        """Raise ``NotLeaderError`` unless we hold a live lease. Returns the
        fencing token for the caller to stamp on its work."""
        if self.is_leader():
            return self.fencing_token
        raise NotLeaderError(
            f"{self._holder} does not hold the '{self._name}' lease; "
            "leader-only work refused (fencing)"
        )

    def release(self) -> None:
        with self._lock:
            if self._lease is not None:
                try:
                    self._store.release(self._lease)
                except Exception:
                    pass
                self._lease = None

    def wait_for_leadership(self, poll_s: float = 5.0, stop: Any = None) -> bool:
        """Block until elected (or ``stop`` — an event with ``is_set`` —
        fires). For loop workers that idle while a peer leads."""
        while not (stop is not None and stop.is_set()):
            if self.acquire_or_renew():
                return True
            time.sleep(poll_s)
        return False


def elector_from_env(
    name: str,
    holder: Optional[str] = None,
    ttl_s: float = 15.0,
    fail_closed: bool = False,
    dsn_env: str = "KORENET_SQL_CONNECTION_STRING",
    dir_env: str = "KORENET_LEASE_DIR",
) -> Optional[LeaderElector]:
    """Build an elector from standard env configuration.

    Order: SQL DSN (``KORENET_SQL_CONNECTION_STRING``) -> file directory
    (``KORENET_LEASE_DIR``, default a per-process tmp dir) -> ``None``.

    With ``fail_closed=False`` and nothing configured, a file store under
    the system temp dir is used — correct for dev and for a single-replica
    deployment, and it keeps the fencing code path exercised in production
    single-replica posture too. With ``fail_closed=True`` and no SQL DSN,
    ``None`` is returned and the caller must refuse leader-only work.
    """
    dsn_candidates = [dsn_env]
    if dsn_env == "KORENET_SQL_CONNECTION_STRING":
        dsn_candidates = [
            "KORENET_SQL_CONNECTION_STRING_ODBC",
            dsn_env,
            "SQL_CONNECTION_STRING",
        ]
    dsn = ""
    for candidate in dsn_candidates:
        dsn = sql_dsn_from_env(candidate)
        if dsn:
            break
    if dsn:
        try:
            return LeaderElector(name, SqlLeaseStore(dsn), holder=holder, ttl_s=ttl_s)
        except Exception as exc:
            log.warning("SQL lease store unavailable for %s: %s", name, exc)
            if fail_closed:
                return None
    if fail_closed:
        return None
    directory = os.getenv(dir_env) or os.path.join(
        tempfile.gettempdir(), "korenet-leases"
    )
    return LeaderElector(name, FileLeaseStore(directory), holder=holder, ttl_s=ttl_s)


# ------------------------------------------------------------- submission journal


JOURNAL_INTENT = "INTENT"
JOURNAL_SUBMITTED = "SUBMITTED"
JOURNAL_CONFIRMED = "CONFIRMED"
JOURNAL_FAILED = "FAILED"


@dataclass
class JournalRecord:
    """Durable record of one external-leg submission.

    Lifecycle: INTENT (decided to submit, nothing sent yet) -> SUBMITTED
    (the leg is dispatched; ``submission_ref`` is set BEFORE we wait on it,
    so a crash here is recoverable) -> CONFIRMED / FAILED.
    """

    key: str
    payload_hash: str
    status: str = JOURNAL_INTENT
    submission_ref: str = ""
    result: Dict[str, Any] = field(default_factory=dict)
    error: str = ""
    holder: str = ""
    epoch: int = 0
    attempts: int = 1
    created_at: float = field(default_factory=_utc_now)
    updated_at: float = field(default_factory=_utc_now)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "payloadHash": self.payload_hash,
            "status": self.status,
            "submissionRef": self.submission_ref,
            "result": self.result,
            "error": self.error,
            "holder": self.holder,
            "epoch": self.epoch,
            "attempts": self.attempts,
            "createdAt": _iso(self.created_at),
            "updatedAt": _iso(self.updated_at),
        }

    def _doc(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "payload_hash": self.payload_hash,
            "status": self.status,
            "submission_ref": self.submission_ref,
            "result": self.result,
            "error": self.error,
            "holder": self.holder,
            "epoch": self.epoch,
            "attempts": self.attempts,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def _from_doc(cls, doc: Dict[str, Any]) -> "JournalRecord":
        return cls(
            key=doc["key"],
            payload_hash=doc["payload_hash"],
            status=doc["status"],
            submission_ref=doc.get("submission_ref", ""),
            result=doc.get("result") or {},
            error=doc.get("error", ""),
            holder=doc.get("holder", ""),
            epoch=int(doc.get("epoch") or 0),
            attempts=int(doc.get("attempts") or 1),
            created_at=float(doc.get("created_at") or _utc_now()),
            updated_at=float(doc.get("updated_at") or _utc_now()),
        )


@dataclass
class JournalBegin:
    """Result of ``SubmissionJournal.begin``."""

    record: JournalRecord
    fresh: bool  # True when this call created the INTENT record


def submission_key(*parts: str) -> str:
    """Deterministic journal key from payment identity + instruction parts."""
    canonical = "|".join(str(p) for p in parts)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def payload_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class SubmissionJournal:
    """Dedupe + in-flight recovery boundary for external submissions."""

    def begin(
        self,
        key: str,
        p_hash: str,
        holder: str = "",
        epoch: int = 0,
    ) -> JournalBegin:
        """Register INTENT for ``key``. Idempotent: a second call with the
        same key and payload hash returns the EXISTING record (fresh=False)
        — the caller must inspect ``record.status`` and decide whether to
        check the original execution instead of resubmitting. A payload
        hash mismatch raises ``JournalConflictError``."""
        raise NotImplementedError

    def mark_submitted(self, key: str, submission_ref: str) -> JournalRecord:
        """Persist the external reference the instant the leg is dispatched,
        before any wait on its outcome."""
        raise NotImplementedError

    def mark_confirmed(self, key: str, result: Dict[str, Any]) -> JournalRecord:
        raise NotImplementedError

    def mark_failed(self, key: str, error: str) -> JournalRecord:
        raise NotImplementedError

    def get(self, key: str) -> Optional[JournalRecord]:
        raise NotImplementedError

    def pending(self) -> List[JournalRecord]:
        """INTENT/SUBMITTED records — in-flight work a recovery pass must
        reconcile before any resubmission."""
        raise NotImplementedError


class FileSubmissionJournal(SubmissionJournal):
    """File-backed journal — one JSON record per key, atomic writes, shared
    volume or dev/test."""

    def __init__(self, directory: str) -> None:
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._lock_file = self._dir / "journal.lock"

    def _path(self, key: str) -> Path:
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", key)
        return self._dir / f"{safe}.journal.json"

    def _save(self, record: JournalRecord) -> JournalRecord:
        record.updated_at = _utc_now()
        _atomic_write_json(self._path(record.key), record._doc())
        return record

    def begin(
        self,
        key: str,
        p_hash: str,
        holder: str = "",
        epoch: int = 0,
    ) -> JournalBegin:
        with _file_lock(self._lock_file):
            doc = _read_json(self._path(key))
            if doc:
                record = JournalRecord._from_doc(doc)
                if record.payload_hash != p_hash:
                    raise JournalConflictError(
                        f"journal key {key} already holds a different payload "
                        f"(status={record.status})"
                    )
                return JournalBegin(record=record, fresh=False)
            record = JournalRecord(
                key=key,
                payload_hash=p_hash,
                holder=holder,
                epoch=epoch,
            )
            return JournalBegin(record=self._save(record), fresh=True)

    def _transition(self, key: str, fn) -> JournalRecord:
        with _file_lock(self._lock_file):
            doc = _read_json(self._path(key))
            if not doc:
                raise FencingError(f"no journal record for {key}")
            record = JournalRecord._from_doc(doc)
            fn(record)
            return self._save(record)

    def mark_submitted(self, key: str, submission_ref: str) -> JournalRecord:
        def _go(record: JournalRecord) -> None:
            if record.status == JOURNAL_CONFIRMED:
                return
            record.status = JOURNAL_SUBMITTED
            record.submission_ref = submission_ref

        return self._transition(key, _go)

    def mark_confirmed(self, key: str, result: Dict[str, Any]) -> JournalRecord:
        def _go(record: JournalRecord) -> None:
            record.status = JOURNAL_CONFIRMED
            record.result = dict(result)

        return self._transition(key, _go)

    def mark_failed(self, key: str, error: str) -> JournalRecord:
        def _go(record: JournalRecord) -> None:
            record.status = JOURNAL_FAILED
            record.error = str(error)
            record.attempts += 1

        return self._transition(key, _go)

    def get(self, key: str) -> Optional[JournalRecord]:
        doc = _read_json(self._path(key))
        return JournalRecord._from_doc(doc) if doc else None

    def pending(self) -> List[JournalRecord]:
        out = []
        for path in self._dir.glob("*.journal.json"):
            doc = _read_json(path)
            if doc:
                record = JournalRecord._from_doc(doc)
                if record.status in (JOURNAL_INTENT, JOURNAL_SUBMITTED):
                    out.append(record)
        return out


class SqlSubmissionJournal(SubmissionJournal):
    """SQL Server journal — ``dbo.kore_submission_journal``."""

    TABLE = "dbo.kore_submission_journal"

    def __init__(self, dsn: str, table: str = TABLE) -> None:
        self._dsn = _normalize_ado_to_odbc(dsn)
        if not self._dsn:
            raise LeaseStoreUnavailable("SQL submission journal requires a DSN")
        self._table = table
        self._ensure_table()

    def _connect(self):
<<<<<<< origin/main
        return _pyodbc_connect(self._dsn)
=======
        return _pyodbc_connect(self._dsn, timeout=int(os.getenv("KORENET_SQL_LOGIN_TIMEOUT_S", "30")), autocommit=True)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f

    def _ensure_table(self) -> None:
        ddl = f"""
        IF OBJECT_ID(N'{self._table}', N'U') IS NULL
        CREATE TABLE {self._table} (
            journal_key NVARCHAR(200) NOT NULL PRIMARY KEY,
            payload_hash NVARCHAR(128) NOT NULL,
            status NVARCHAR(20) NOT NULL,
            submission_ref NVARCHAR(300) NOT NULL DEFAULT '',
            result NVARCHAR(MAX) NULL,
            error NVARCHAR(2000) NOT NULL DEFAULT '',
            holder NVARCHAR(300) NOT NULL DEFAULT '',
            epoch BIGINT NOT NULL DEFAULT 0,
            attempts INT NOT NULL DEFAULT 1,
            created_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME(),
            updated_at DATETIMEOFFSET NOT NULL DEFAULT SYSUTCDATETIME()
        );"""
        with closing(self._connect()) as connection:
            connection.execute(ddl)

    @staticmethod
    def _row_to_record(row) -> JournalRecord:
        import datetime

        def _ts(value) -> float:
            if isinstance(value, datetime.datetime):
                if value.tzinfo is None:
                    value = value.replace(tzinfo=datetime.timezone.utc)
                return value.timestamp()
            return float(value or 0)

        return JournalRecord(
            key=row[0],
            payload_hash=row[1],
            status=row[2],
            submission_ref=row[3] or "",
            result=json.loads(row[4]) if row[4] else {},
            error=row[5] or "",
            holder=row[6] or "",
            epoch=int(row[7] or 0),
            attempts=int(row[8] or 1),
            created_at=_ts(row[9]),
            updated_at=_ts(row[10]),
        )

    _COLS = (
        "journal_key, payload_hash, status, submission_ref, result, error, "
        "holder, epoch, attempts, CONVERT(datetime2, created_at), CONVERT(datetime2, updated_at)"
    )

    def begin(
        self,
        key: str,
        p_hash: str,
        holder: str = "",
        epoch: int = 0,
    ) -> JournalBegin:
        with closing(self._connect()) as connection:
            try:
                connection.execute(
                    f"INSERT INTO {self._table} "
                    "(journal_key, payload_hash, status, holder, epoch) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (key, p_hash, JOURNAL_INTENT, holder, epoch),
                )
                return JournalBegin(
                    record=self.get(key),  # type: ignore[arg-type]
                    fresh=True,
                )
            except Exception:
                pass  # PK collision — record exists; inspect it
            row = connection.execute(
                f"SELECT {self._COLS} FROM {self._table} WHERE journal_key=?",
                (key,),
            ).fetchone()
            if row is None:
                raise FencingError(f"journal insert failed for {key}")
            record = self._row_to_record(row)
            if record.payload_hash != p_hash:
                raise JournalConflictError(
                    f"journal key {key} already holds a different payload "
                    f"(status={record.status})"
                )
            return JournalBegin(record=record, fresh=False)

    def mark_submitted(self, key: str, submission_ref: str) -> JournalRecord:
        with closing(self._connect()) as connection:
            connection.execute(
                f"UPDATE {self._table} SET status=?, submission_ref=?, "
                "updated_at=SYSUTCDATETIME() "
                "WHERE journal_key=? AND status<>?",
                (JOURNAL_SUBMITTED, submission_ref, key, JOURNAL_CONFIRMED),
            )
        record = self.get(key)
        if record is None:
            raise FencingError(f"no journal record for {key}")
        return record

    def mark_confirmed(self, key: str, result: Dict[str, Any]) -> JournalRecord:
        with closing(self._connect()) as connection:
            connection.execute(
                f"UPDATE {self._table} SET status=?, result=?, "
                "updated_at=SYSUTCDATETIME() WHERE journal_key=?",
                (JOURNAL_CONFIRMED, json.dumps(result, default=str), key),
            )
        record = self.get(key)
        if record is None:
            raise FencingError(f"no journal record for {key}")
        return record

    def mark_failed(self, key: str, error: str) -> JournalRecord:
        with closing(self._connect()) as connection:
            connection.execute(
                f"UPDATE {self._table} SET status=?, error=?, attempts=attempts+1, "
                "updated_at=SYSUTCDATETIME() WHERE journal_key=?",
                (JOURNAL_FAILED, str(error)[:1900], key),
            )
        record = self.get(key)
        if record is None:
            raise FencingError(f"no journal record for {key}")
        return record

    def get(self, key: str) -> Optional[JournalRecord]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                f"SELECT {self._COLS} FROM {self._table} WHERE journal_key=?",
                (key,),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def pending(self) -> List[JournalRecord]:
        with closing(self._connect()) as connection:
            rows = connection.execute(
                f"SELECT {self._COLS} FROM {self._table} " "WHERE status IN (?, ?)",
                (JOURNAL_INTENT, JOURNAL_SUBMITTED),
            ).fetchall()
        return [self._row_to_record(r) for r in rows]


def journal_from_env(
    dsn_env: str = "KORENET_SQL_CONNECTION_STRING",
    dir_env: str = "KORENET_JOURNAL_DIR",
    fallback_dir: Optional[str] = None,
) -> SubmissionJournal:
    """Journal from env: SQL DSN first, then ``KORENET_JOURNAL_DIR``, then a
    per-process tmp dir (single-replica correctness, no cross-replica
    dedupe — log makes the posture explicit)."""
    dsn = sql_dsn_from_env(dsn_env)
    if dsn:
        try:
            return SqlSubmissionJournal(dsn)
        except Exception as exc:
            log.warning("SQL submission journal unavailable: %s", exc)
    directory = (
        os.getenv(dir_env)
        or fallback_dir
        or os.path.join(tempfile.gettempdir(), "korenet-journal")
    )
    if not os.getenv(dir_env):
        log.info(
            "submission journal using %s — dedupe is per-filesystem; set %s "
            "or %s for cross-replica dedupe",
            directory,
            dir_env,
            dsn_env,
        )
    return FileSubmissionJournal(directory)


__all__ = [
    "REQUIRES_SINGLE_ACTIVE_LEADER",
    "FencingError",
    "NotLeaderError",
    "LeaseStoreUnavailable",
    "JournalConflictError",
    "LeaseRecord",
    "LeaseStore",
    "FileLeaseStore",
    "SqlLeaseStore",
    "LeaderElector",
    "elector_from_env",
    "JOURNAL_INTENT",
    "JOURNAL_SUBMITTED",
    "JOURNAL_CONFIRMED",
    "JOURNAL_FAILED",
    "JournalRecord",
    "JournalBegin",
    "SubmissionJournal",
    "FileSubmissionJournal",
    "SqlSubmissionJournal",
    "journal_from_env",
    "submission_key",
    "payload_hash",
    "sql_dsn_from_env",
    "default_holder",
]
