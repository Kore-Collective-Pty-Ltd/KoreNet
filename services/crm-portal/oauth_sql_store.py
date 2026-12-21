"""Shared SQL-backed, single-use OAuth flows and login handoffs."""

import hashlib
import json
import threading

from sqlserver_store import Pool, connection_string

PUT_SQL = """INSERT INTO crm.auth_ephemera
    (scope_sha256, kind, key_sha256, payload_json, expires_at)
    VALUES (?, ?, ?, ?, DATEADD(second, ?, SYSUTCDATETIME()))"""
TAKE_SQL = """DELETE FROM crm.auth_ephemera WITH (ROWLOCK)
    OUTPUT deleted.payload_json
    WHERE scope_sha256 = ? AND kind = ? AND key_sha256 = ?
      AND expires_at > SYSUTCDATETIME()"""
PURGE_SQL = """DELETE TOP (100) FROM crm.auth_ephemera
    WHERE scope_sha256 = ? AND expires_at <= SYSUTCDATETIME()"""
READY_SQL = """SELECT CASE WHEN OBJECT_ID(N'crm.auth_ephemera', N'U') IS NULL THEN 0 ELSE 1 END,
    HAS_PERMS_BY_NAME(N'crm.auth_ephemera', N'OBJECT', N'SELECT'),
    HAS_PERMS_BY_NAME(N'crm.auth_ephemera', N'OBJECT', N'INSERT'),
    HAS_PERMS_BY_NAME(N'crm.auth_ephemera', N'OBJECT', N'DELETE')"""


class SqlOAuthStore:
    def __init__(self, tenant_id, client_id, connect=None):
        if not tenant_id or not client_id:
            raise ValueError("OAuth SQL scope requires tenant and client")
        self.scope = hashlib.sha256(f"{tenant_id}|{client_id}".encode()).hexdigest()
        self.connect = connect or self._connect
        self._connection = None
        self._lock = threading.Lock()

    @staticmethod
    def _connect():
        return Pool(connection_string())._connect()

    def _open(self):
        if self._connection is None:
            self._connection = self.connect()
        return self._connection

    def _drop(self):
        connection, self._connection = self._connection, None
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass

    def _run(self, operation):
        # One persistent connection per store: the readiness hook runs on every
        # probe, and a fresh pyodbc login per call was intermittently hitting
        # HYT00 login timeouts against Azure SQL. A dead connection is dropped
        # and reconnected once before the failure surfaces.
        with self._lock:
            failure = None
            for _ in range(2):
                try:
                    return operation(self._open())
                except Exception as exc:
                    failure = exc
                    self._drop()
            raise failure

    def _key(self, kind, key):
        if kind not in {"oauth-flow", "login-ticket"}:
            raise ValueError("Unsupported OAuth record kind")
        if not isinstance(key, str) or not 16 <= len(key) <= 512:
            raise ValueError("Invalid OAuth record key")
        return self.scope, kind, hashlib.sha256(key.encode()).hexdigest()

    def assert_ready(self):
        def check(connection):
            cursor = None
            try:
                cursor = connection.cursor()
                cursor.execute(READY_SQL)
                row = cursor.fetchone()
                if not row or any(value != 1 for value in row):
                    raise RuntimeError(
                        "OAuth SQL schema or permissions are unavailable"
                    )
            finally:
                connection.rollback()
                if cursor is not None:
                    cursor.close()

        self._run(check)

    def put(self, kind, key, payload, ttl_seconds):
        identity = self._key(kind, key)
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 900:
            raise ValueError("Invalid OAuth expiry")
        serialized = json.dumps(payload, separators=(",", ":"))
        if not isinstance(payload, dict) or len(serialized.encode()) > 65536:
            raise ValueError("Invalid OAuth payload")

        def write(connection):
            cursor = None
            try:
                cursor = connection.cursor()
                cursor.execute(PURGE_SQL, (self.scope,))
                cursor.execute(PUT_SQL, (*identity, serialized, ttl_seconds))
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            finally:
                if cursor is not None:
                    cursor.close()

        self._run(write)

    def take(self, kind, key):
        identity = self._key(kind, key)

        def consume(connection):
            cursor = None
            try:
                cursor = connection.cursor()
                cursor.execute(TAKE_SQL, identity)
                row = cursor.fetchone()
                payload = json.loads(row[0]) if row else None
                if payload is not None and not isinstance(payload, dict):
                    raise ValueError("Invalid stored OAuth payload")
                connection.commit()
                return payload
            except BaseException:
                connection.rollback()
                raise
            finally:
                if cursor is not None:
                    cursor.close()

        return self._run(consume)
