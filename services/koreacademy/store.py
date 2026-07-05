#!/usr/bin/env python3
"""KoreAcademy persistent learner-progress + credential store.

This module provides a single durable home for KoreAcademy learner state
(enrollments, exam attempts and issued credentials) that the Flask portal in
``app.py`` keeps only in volatile in-memory dicts today.

Design goals (see AGENTS.md):

* **Zero required configuration to import.** Importing this module never reads
  required env, never connects to anything and never raises. A process can
  ``import store`` with no PostgreSQL driver installed and no env set.
* **Fail-open / degrade.** If ``KORENET_PG_CONNECTION_STRING`` is set *and* a
  psycopg driver (v3 ``psycopg`` or legacy ``psycopg2``) is importable, the
  store transparently persists to a ``koreacademy`` schema in PostgreSQL. On
  *any* connection, driver or query error it logs a structured warning and
  silently falls back to a thread-safe in-memory implementation so the portal
  always works.
* **No secrets / no extra PII.** Only the learner email already present in the
  ``app.py`` credential records is persisted; nothing else.

Credential semantics mirror ``app.py._issue_credential`` exactly: credentials
are idempotent per ``(email, course_id)`` and the best (highest) score wins,
with ties resolved in favour of the newest record.

Public symbols:

* ``get_store() -> LearnerStore`` -- module-level singleton selected by env.
* ``LearnerStore`` -- the thread-safe in-memory implementation.
* ``PostgresLearnerStore`` -- the PostgreSQL-backed variant (subclass of
  ``LearnerStore``; degrades to its in-memory parent on any backend error).
"""

from __future__ import annotations

import os
import threading
from typing import Any, Dict, List, Optional

# Structured, correlation-aware logging is best-effort. The portal must keep
# working even if the observability module is unavailable, so the import is
# guarded and every log call routes through ``_log_*`` helpers that never raise.
try:  # pragma: no cover - exercised only when observability is present
    from korenet_observability import KoreSovereignLogger

    _LOGGER: Optional["KoreSovereignLogger"] = KoreSovereignLogger("koreacademy-store")
except Exception:  # pragma: no cover - degrade silently
    _LOGGER = None

__all__ = ["get_store", "LearnerStore", "PostgresLearnerStore"]

_PG_SCHEMA = "koreacademy"

# Canonical credential record column order (matches app.py record keys).
_CREDENTIAL_COLUMNS = (
    "course_id",
    "title",
    "track_name",
    "credential",
    "credential_id",
    "score",
    "issued",
    "lick",
    "email",
)


def _log_warning(
    message: str, operation: str, correlation_id: Optional[str] = None, **ctx: Any
) -> None:
    if _LOGGER is None:
        return
    try:
        _LOGGER.warning(
            message, operation=operation, correlationId=correlation_id, **ctx
        )
    except Exception:
        pass


def _log_info(
    message: str, operation: str, correlation_id: Optional[str] = None, **ctx: Any
) -> None:
    if _LOGGER is None:
        return
    try:
        _LOGGER.info(message, operation=operation, correlationId=correlation_id, **ctx)
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# In-memory implementation (thread-safe)                                       #
# --------------------------------------------------------------------------- #
class LearnerStore:
    """Thread-safe in-memory learner-progress + credential store.

    Mirrors the data the Flask portal keeps in module-level dicts, but behind a
    stable API so the persistence backend can be swapped without touching the
    portal. All mutating operations take a single re-entrant-free ``Lock``.
    """

    backend = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        # email -> { course_id: record }
        self._credentials: Dict[str, Dict[str, Dict[str, Any]]] = {}
        # email -> set(course_id)
        self._enrollments: Dict[str, set] = {}
        # email -> set(course_id) that has at least one passing attempt
        self._passed: Dict[str, set] = {}
        # email -> attempt count
        self._attempts: Dict[str, int] = {}
        # every email ever seen on any write path
        self._learners: set = set()

    # -- writes ------------------------------------------------------------- #
    def record_enrollment(
        self, email: str, course_id: str, *, correlation_id: Optional[str] = None
    ) -> None:
        with self._lock:
            self._learners.add(email)
            self._enrollments.setdefault(email, set()).add(course_id)

    def record_attempt(
        self,
        email: str,
        course_id: str,
        score: int,
        passed: bool,
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        with self._lock:
            self._learners.add(email)
            self._attempts[email] = self._attempts.get(email, 0) + 1
            if passed:
                self._passed.setdefault(email, set()).add(course_id)

    def save_credential(self, email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        """Persist a credential idempotently, keeping the best score.

        Ties favour the newest record, matching ``app.py._issue_credential``.
        Returns the record that is now authoritative for ``(email, course_id)``.
        """
        course_id = record["course_id"]
        score = int(record.get("score", 0) or 0)
        stored = dict(record)
        with self._lock:
            self._learners.add(email)
            user_creds = self._credentials.setdefault(email, {})
            existing = user_creds.get(course_id)
            if not existing or score >= int(existing.get("score", 0) or 0):
                user_creds[course_id] = stored
                return dict(stored)
            return dict(existing)

    # -- reads -------------------------------------------------------------- #
    def get_credentials(self, email: str) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return {
                cid: dict(rec) for cid, rec in self._credentials.get(email, {}).items()
            }

    def all_credentials(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [
                dict(rec)
                for creds in self._credentials.values()
                for rec in creds.values()
            ]

    def progress(self, email: str) -> Dict[str, int]:
        with self._lock:
            return {
                "enrolled": len(self._enrollments.get(email, set())),
                "passed": len(self._passed.get(email, set())),
                "attempts": self._attempts.get(email, 0),
                "credentials": len(self._credentials.get(email, {})),
            }

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "learners": len(self._learners),
                "credentials_issued": sum(len(c) for c in self._credentials.values()),
                "attempts": sum(self._attempts.values()),
                "backend": self.backend,
            }

    def health(self) -> Dict[str, str]:
        return {"status": "ok", "backend": self.backend}


# --------------------------------------------------------------------------- #
# PostgreSQL implementation                                                    #
# --------------------------------------------------------------------------- #
def _load_pg_driver():
    """Return ``(name, module)`` for the first importable psycopg driver.

    Lazy: nothing is imported until this is called, so the module imports
    cleanly with no driver installed. Returns ``(None, None)`` if neither
    psycopg v3 nor psycopg2 is available.
    """
    try:
        import psycopg  # type: ignore  # noqa: F401  (psycopg v3)

        return "psycopg", psycopg
    except Exception:
        pass
    try:
        import psycopg2  # type: ignore  # noqa: F401  (legacy)

        return "psycopg2", psycopg2
    except Exception:
        pass
    return None, None


_SCHEMA_DDL = (
    f"CREATE SCHEMA IF NOT EXISTS {_PG_SCHEMA}",
    f"""
    CREATE TABLE IF NOT EXISTS {_PG_SCHEMA}.learners (
        email      TEXT PRIMARY KEY,
        first_seen TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    f"""
    CREATE TABLE IF NOT EXISTS {_PG_SCHEMA}.enrollments (
        email       TEXT NOT NULL,
        course_id   TEXT NOT NULL,
        enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        PRIMARY KEY (email, course_id)
    )
    """,
    f"""
    CREATE TABLE IF NOT EXISTS {_PG_SCHEMA}.attempts (
        id           BIGSERIAL PRIMARY KEY,
        email        TEXT NOT NULL,
        course_id    TEXT NOT NULL,
        score        INTEGER NOT NULL,
        passed       BOOLEAN NOT NULL,
        attempted_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    f"""
    CREATE TABLE IF NOT EXISTS {_PG_SCHEMA}.credentials (
        email         TEXT NOT NULL,
        course_id     TEXT NOT NULL,
        title         TEXT,
        track_name    TEXT,
        credential    TEXT,
        credential_id TEXT,
        score         INTEGER NOT NULL DEFAULT 0,
        issued        TEXT,
        lick          TEXT,
        PRIMARY KEY (email, course_id)
    )
    """,
)


class PostgresLearnerStore(LearnerStore):
    """PostgreSQL-backed learner store.

    Subclasses :class:`LearnerStore` so that any backend error at runtime can
    transparently degrade to the in-memory parent implementation (the portal
    must never break because PostgreSQL hiccups). The schema is created lazily
    and idempotently at construction; if that fails the constructor raises and
    :func:`get_store` falls back to in-memory.
    """

    backend = "postgres"

    def __init__(self, conninfo: str) -> None:
        super().__init__()
        self._conninfo = conninfo
        self._driver_name, self._driver = _load_pg_driver()
        if self._driver is None:
            raise RuntimeError("no psycopg driver available")
        self._degraded = False
        self._init_schema()

    # -- connection plumbing ------------------------------------------------ #
    def _connect(self):
        return self._driver.connect(self._conninfo)

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                for ddl in _SCHEMA_DDL:
                    cur.execute(ddl)
            conn.commit()
        finally:
            conn.close()

    def _degrade(
        self, operation: str, exc: Exception, correlation_id: Optional[str]
    ) -> None:
        """Mark the store degraded and log a structured warning (once-noisy)."""
        self._degraded = True
        _log_warning(
            f"KoreAcademy store PostgreSQL operation failed; serving from in-memory fallback: {exc}",
            operation=operation,
            correlation_id=correlation_id,
            backend=self.backend,
            driver=self._driver_name,
            error_type=type(exc).__name__,
        )

    # -- writes ------------------------------------------------------------- #
    def record_enrollment(
        self, email: str, course_id: str, *, correlation_id: Optional[str] = None
    ) -> None:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_PG_SCHEMA}.learners (email) VALUES (%s) "
                        "ON CONFLICT (email) DO NOTHING",
                        (email,),
                    )
                    cur.execute(
                        f"INSERT INTO {_PG_SCHEMA}.enrollments (email, course_id) "
                        "VALUES (%s, %s) ON CONFLICT (email, course_id) DO NOTHING",
                        (email, course_id),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            self._degrade("record_enrollment", exc, correlation_id)
            super().record_enrollment(email, course_id, correlation_id=correlation_id)

    def record_attempt(
        self,
        email: str,
        course_id: str,
        score: int,
        passed: bool,
        *,
        correlation_id: Optional[str] = None,
    ) -> None:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_PG_SCHEMA}.learners (email) VALUES (%s) "
                        "ON CONFLICT (email) DO NOTHING",
                        (email,),
                    )
                    cur.execute(
                        f"INSERT INTO {_PG_SCHEMA}.attempts (email, course_id, score, passed) "
                        "VALUES (%s, %s, %s, %s)",
                        (email, course_id, int(score), bool(passed)),
                    )
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:
            self._degrade("record_attempt", exc, correlation_id)
            super().record_attempt(
                email, course_id, score, passed, correlation_id=correlation_id
            )

    def save_credential(self, email: str, record: Dict[str, Any]) -> Dict[str, Any]:
        course_id = record["course_id"]
        score = int(record.get("score", 0) or 0)
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {_PG_SCHEMA}.learners (email) VALUES (%s) "
                        "ON CONFLICT (email) DO NOTHING",
                        (email,),
                    )
                    # Idempotent upsert keeping the best score; ties favour the
                    # incoming record (>=) to mirror app.py._issue_credential.
                    cur.execute(
                        f"""
                        INSERT INTO {_PG_SCHEMA}.credentials
                            (email, course_id, title, track_name, credential,
                             credential_id, score, issued, lick)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (email, course_id) DO UPDATE SET
                            title         = EXCLUDED.title,
                            track_name    = EXCLUDED.track_name,
                            credential    = EXCLUDED.credential,
                            credential_id = EXCLUDED.credential_id,
                            score         = EXCLUDED.score,
                            issued        = EXCLUDED.issued,
                            lick          = EXCLUDED.lick
                        WHERE EXCLUDED.score >= {_PG_SCHEMA}.credentials.score
                        """,
                        (
                            email,
                            course_id,
                            record.get("title"),
                            record.get("track_name"),
                            record.get("credential"),
                            record.get("credential_id"),
                            score,
                            record.get("issued"),
                            record.get("lick"),
                        ),
                    )
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_PG_SCHEMA}.credentials WHERE email = %s AND course_id = %s",
                        (email, course_id),
                    )
                    row = cur.fetchone()
                conn.commit()
            finally:
                conn.close()
            if row is not None:
                return self._row_to_record(row)
            return dict(record)
        except Exception as exc:
            self._degrade("save_credential", exc, correlation_id=None)
            return super().save_credential(email, record)

    # -- reads -------------------------------------------------------------- #
    def get_credentials(self, email: str) -> Dict[str, Dict[str, Any]]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_PG_SCHEMA}.credentials WHERE email = %s",
                        (email,),
                    )
                    rows = cur.fetchall()
            finally:
                conn.close()
            return {row[0]: self._row_to_record(row) for row in rows}
        except Exception as exc:
            self._degrade("get_credentials", exc, correlation_id=None)
            return super().get_credentials(email)

    def all_credentials(self) -> List[Dict[str, Any]]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT {', '.join(_CREDENTIAL_COLUMNS)} "
                        f"FROM {_PG_SCHEMA}.credentials"
                    )
                    rows = cur.fetchall()
            finally:
                conn.close()
            return [self._row_to_record(row) for row in rows]
        except Exception as exc:
            self._degrade("all_credentials", exc, correlation_id=None)
            return super().all_credentials()

    def progress(self, email: str) -> Dict[str, int]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(
                        f"SELECT count(*) FROM {_PG_SCHEMA}.enrollments WHERE email = %s",
                        (email,),
                    )
                    enrolled = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(DISTINCT course_id) FROM {_PG_SCHEMA}.attempts "
                        "WHERE email = %s AND passed = TRUE",
                        (email,),
                    )
                    passed = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(*) FROM {_PG_SCHEMA}.attempts WHERE email = %s",
                        (email,),
                    )
                    attempts = int(cur.fetchone()[0])
                    cur.execute(
                        f"SELECT count(*) FROM {_PG_SCHEMA}.credentials WHERE email = %s",
                        (email,),
                    )
                    credentials = int(cur.fetchone()[0])
            finally:
                conn.close()
            return {
                "enrolled": enrolled,
                "passed": passed,
                "attempts": attempts,
                "credentials": credentials,
            }
        except Exception as exc:
            self._degrade("progress", exc, correlation_id=None)
            return super().progress(email)

    def stats(self) -> Dict[str, Any]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute(f"SELECT count(*) FROM {_PG_SCHEMA}.learners")
                    learners = int(cur.fetchone()[0])
                    cur.execute(f"SELECT count(*) FROM {_PG_SCHEMA}.credentials")
                    credentials_issued = int(cur.fetchone()[0])
                    cur.execute(f"SELECT count(*) FROM {_PG_SCHEMA}.attempts")
                    attempts = int(cur.fetchone()[0])
            finally:
                conn.close()
            return {
                "learners": learners,
                "credentials_issued": credentials_issued,
                "attempts": attempts,
                "backend": self.backend,
            }
        except Exception as exc:
            self._degrade("stats", exc, correlation_id=None)
            return super().stats()

    def health(self) -> Dict[str, str]:
        try:
            conn = self._connect()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
            finally:
                conn.close()
            return {"status": "ok", "backend": self.backend}
        except Exception as exc:
            self._degrade("health", exc, correlation_id=None)
            return {"status": "degraded", "backend": self.backend}

    @staticmethod
    def _row_to_record(row) -> Dict[str, Any]:
        return {col: row[idx] for idx, col in enumerate(_CREDENTIAL_COLUMNS)}


# --------------------------------------------------------------------------- #
# Singleton selection                                                          #
# --------------------------------------------------------------------------- #
_STORE_LOCK = threading.Lock()
_STORE: Optional[LearnerStore] = None


def _build_store() -> LearnerStore:
    conninfo = os.environ.get("KORENET_PG_CONNECTION_STRING")
    if conninfo:
        driver_name, _ = _load_pg_driver()
        if driver_name is not None:
            try:
                store = PostgresLearnerStore(conninfo)
                _log_info(
                    "KoreAcademy store initialized with PostgreSQL backend",
                    operation="get_store",
                    backend="postgres",
                    driver=driver_name,
                )
                return store
            except Exception as exc:
                _log_warning(
                    f"KoreAcademy PostgreSQL store unavailable; using in-memory fallback: {exc}",
                    operation="get_store",
                    backend="memory",
                    error_type=type(exc).__name__,
                )
        else:
            _log_warning(
                "KORENET_PG_CONNECTION_STRING set but no psycopg driver installed; "
                "using in-memory fallback",
                operation="get_store",
                backend="memory",
            )
    return LearnerStore()


def get_store() -> LearnerStore:
    """Return the process-wide learner store singleton.

    The backend is chosen once, the first time this is called: PostgreSQL if
    ``KORENET_PG_CONNECTION_STRING`` is set and a psycopg driver is importable
    and reachable, otherwise the thread-safe in-memory implementation.
    """
    global _STORE
    if _STORE is None:
        with _STORE_LOCK:
            if _STORE is None:
                _STORE = _build_store()
    return _STORE
