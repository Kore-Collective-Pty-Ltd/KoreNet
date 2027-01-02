"""Shared SQL Server / Azure SQL connection helpers for KoreNet scripts.

Postgres is retired. Every script that needs a database connection resolves a
SQL Server connection string through ``sql_connection_string()`` and opens it
through ``connect()`` (pyodbc). No ``KORENET_PG_*`` / ``POSTGRES_*`` variables
are ever consulted — fail-closed when nothing resolvable is set.

Resolution order (first non-empty wins):

  1. ``env`` argument (if given an env-var name or a literal connstring)
  2. ``KORENET_SQL_CONNECTION_STRING``
  3. ``SQL_CONNECTION_STRING``
  4. ``ConnectionStrings__SqlConnection``, ``ConnectionStrings__FabricSqlDb``,
     ``ConnectionStrings__KoreNetDb``
  5. ``SQL_SERVER`` + ``SQL_DATABASE`` (composed into an ADO connstring;
     ``SQL_USER``/``SQL_PASSWORD`` or AAD service-principal vars may complete it)

``connect()`` returns a lightweight compat wrapper whose cursors translate
percent-format placeholders (``%s`` and ``%(name)s`` + mapping params) into
pyodbc ``?`` positional markers, so ported scripts keep their execute() shape.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Mapping

_CONN_VARS = (
    "KORENET_SQL_CONNECTION_STRING",
    "SQL_CONNECTION_STRING",
    "ConnectionStrings__SqlConnection",
    "ConnectionStrings__FabricSqlDb",
    "ConnectionStrings__KoreNetDb",
)

_LOOKS_LIKE_CONNSTR = re.compile(r"(?i)(server|data source|host|driver|dsn)\s*=")


def _nonempty(value) -> str:
    return (value or "").strip()


def sql_connection_string(env: str | None = None) -> str:
    """Resolve the SQL Server connection string, fail-closed.

    ``env`` may be an env-var name to check first, or a literal connection
    string. Raises RuntimeError when nothing resolvable is set.
    """
    if env:
        candidate = _nonempty(env)
        if "=" in candidate:  # literal connstring passed through
            return candidate
        candidate = _nonempty(os.environ.get(candidate))
        if candidate:
            return candidate

    for var in _CONN_VARS:
        value = _nonempty(os.environ.get(var))
        if value:
            return value

    server = _nonempty(os.environ.get("SQL_SERVER"))
    database = _nonempty(os.environ.get("SQL_DATABASE"))
    if server and database:
        parts = [f"Server={server}", f"Database={database}"]
        user = _nonempty(os.environ.get("SQL_USER") or os.environ.get("SQL_USERNAME"))
        password = _nonempty(os.environ.get("SQL_PASSWORD"))
        if user:
            parts.append(f"User Id={user}")
        if password:
            parts.append(f"Password={password}")
        client_id = _nonempty(os.environ.get("AZURE_CLIENT_ID"))
        client_secret = _nonempty(os.environ.get("AZURE_CLIENT_SECRET"))
        if client_id and not user:
            parts.append(f"User Id={client_id}")
            parts.append(f"Password={client_secret}")
            parts.append("Authentication=Active Directory Service Principal")
        parts.append("Encrypt=yes")
        parts.append("TrustServerCertificate=no")
        return ";".join(parts)

    raise RuntimeError(
        "FAIL-CLOSED: no SQL Server connection string resolvable. Set one of "
        + ", ".join(_CONN_VARS)
        + " (or SQL_SERVER + SQL_DATABASE). Postgres variables are not honoured."
    )


def _split_ado(connstr: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for chunk in connstr.split(";"):
        if "=" not in chunk:
            continue
        key, _, value = chunk.partition("=")
        parts[key.strip().lower()] = value.strip()
    return parts


def _reject_retired_sql_endpoint(server: str, port: str = "") -> None:
    """Reject known retired endpoints without echoing connection credentials."""
    if (
        re.search(r"(?i)(?:^|\.)postgres\.database\.azure\.com(?:[,:]|$)", server)
        or re.search(r"[,:]\s*5432$", server.strip())
        or port.strip() == "5432"
    ):
        raise RuntimeError(
            "FAIL-CLOSED: retired database endpoint; configure Azure SQL"
        )


def to_pyodbc(connstr: str) -> str:
    """Translate an ADO-style SQL Server connection string to ODBC."""
    raw = _nonempty(connstr)
    if not raw:
        raise RuntimeError("to_pyodbc: empty connection string")
    if re.match(r"(?i)^postgres(ql)?://", raw) or (
        ";" not in raw
        and re.search(r"(?i)(?:^|\s)host\s*=", raw)
        and re.search(r"(?i)\s(?:dbname|user|port|sslmode)\s*=", raw)
    ):
        raise RuntimeError(
            "FAIL-CLOSED: retired database connection format; configure Azure SQL"
        )

    parts = _split_ado(raw)
    if re.match(r"(?i)^\s*(driver|dsn)\s*=", raw):
        driver = parts.get("driver", "").strip("{} ")
        if re.search(r"(?i)postgres(ql)?", driver):
            raise RuntimeError(
                "FAIL-CLOSED: retired database driver; configure Azure SQL"
            )
        _reject_retired_sql_endpoint(
            parts.get("server") or parts.get("host") or parts.get("data source") or "",
            parts.get("port", ""),
        )
        return raw  # existing ODBC configuration

    server = database = uid = pwd = None
    auth = None

    server = (
        parts.get("server")
        or parts.get("data source")
        or parts.get("address")
        or parts.get("host")
        or ""
    )
    server = re.sub(r"(?i)^tcp:", "", server)
    # ADO may use host:port or host,port; ODBC wants host,port.
    if ":" in server and "," not in server:
        host, _, port = server.rpartition(":")
        if port.isdigit():
            server = f"{host},{port}"
    if parts.get("port") and "," not in server:
        server = f"{server},{parts['port']}"
    database = parts.get("database") or parts.get("initial catalog")
    uid = (
        parts.get("user id")
        or parts.get("uid")
        or parts.get("userid")
        or parts.get("username")
        or parts.get("user")
    )
    pwd = parts.get("password") or parts.get("pwd")
    auth = parts.get("authentication")

    _reject_retired_sql_endpoint(server, parts.get("port", ""))

    if not server:
        raise RuntimeError("to_pyodbc: no server/host in connection string")
    if not database:
        database = "master"

    out = [
        f"DRIVER={{{_pick_sql_driver()}}}",
        f"SERVER={server}",
        f"DATABASE={database}",
    ]
    if auth and "service principal" in auth.lower():
        out.append("Authentication=ActiveDirectoryServicePrincipal")
        if uid:
            out.append(f"UID={uid}")
        if pwd:
            out.append(f"PWD={pwd}")
    elif auth and "active directory" in auth.lower():
        normalized_auth = re.sub(r"\s+", "", auth)
        out.append(f"Authentication={normalized_auth}")
        if uid:
            out.append(f"UID={uid}")
        if pwd:
            out.append(f"PWD={pwd}")
    elif uid is not None or pwd is not None:
        if uid:
            out.append(f"UID={uid}")
        if pwd:
            out.append(f"PWD={pwd}")
    else:
        out.append("Trusted_Connection=yes")
    out.append("Encrypt=yes")
    out.append("TrustServerCertificate=no")
    return ";".join(out)


def _pick_sql_driver() -> str:
    """Choose the best installed SQL Server ODBC driver.

    Prefers Driver 18, falls back to Driver 17 (or any installed
    'ODBC Driver NN for SQL Server', highest version first). Fails closed
    when none is installed.
    """
    import pyodbc

    installed = [
        d
        for d in pyodbc.drivers()
        if re.match(r"(?i)^ODBC Driver \d+ for SQL Server$", d)
    ]
    if not installed:
        raise RuntimeError(
            "FAIL-CLOSED: no 'ODBC Driver NN for SQL Server' installed "
            f"(have: {pyodbc.drivers()!r})"
        )
    return sorted(
        installed, key=lambda d: int(re.search(r"\d+", d).group()), reverse=True
    )[0]


def _aad_access_token() -> str:
    """Resolve an Azure AD access token for database.windows.net.

    Order: explicit token, configured workload/managed identity, then Azure CLI
    for environments without managed identity. Returns an empty string when
    token acquisition fails; callers enforce authentication requirements.
    """
    token = _nonempty(os.environ.get("KORENET_SQL_ACCESS_TOKEN"))
    if token:
        return token
    if any(
        _nonempty(os.environ.get(name))
        for name in ("AZURE_FEDERATED_TOKEN_FILE", "IDENTITY_ENDPOINT", "MSI_ENDPOINT")
    ):
        try:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential(
                exclude_interactive_browser_credential=True,
                exclude_cli_credential=True,
                exclude_developer_cli_credential=True,
                exclude_shared_token_cache_credential=True,
                exclude_visual_studio_code_credential=True,
                exclude_powershell_credential=True,
            )
            return _nonempty(
                credential.get_token("https://database.windows.net/.default").token
            )
        except Exception:
            return ""
    az = shutil.which("az")
    if not az:
        return ""
    try:
        import json as _json
        import subprocess

        out = subprocess.run(
            [
                az,
                "account",
                "get-access-token",
                "--resource",
                "https://database.windows.net",
                "--query",
                "accessToken",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if out.returncode == 0:
            return _nonempty(out.stdout)
    except Exception:
        pass
    return ""


_SQL_COPT_SS_ACCESS_TOKEN = 1256


def _token_attrs_before(token: str):
    """Pack an AAD access token for pyodbc attrs_before
    (SQL_COPT_SS_ACCESS_TOKEN), per MS docs."""
    import struct

    tok_bytes = token.encode("utf-16-le")
    return {
        _SQL_COPT_SS_ACCESS_TOKEN: struct.pack(
            f"<I{len(tok_bytes)}s", len(tok_bytes), tok_bytes
        )
    }


def _translate_dollar(sql: str, params):
    """Translate numbered ``$n`` placeholders to pyodbc ``?``.

    ``params`` may be a sequence (positional args unpacked by callers into
    *params) or a single value. ``ANY($n::type[])`` array predicates are
    expanded to ``IN (?, ?, ...)`` consuming that element of params.
    """
    if params is None:
        return sql, None
    if not isinstance(params, (tuple, list)) or isinstance(params, Mapping):
        params = (params,)

    params = list(params)
    out_params: list = []
    any_re = r"(?:=\s*ANY|IN)\s*\(\s*\$(\d+)(::\w+(\[\])?)?\s*\)"
    token_re = re.compile(any_re + r"|\$(\d+)")

    def _emit(match):
        if match.group(1):  # ANY(...) — expand to IN list
            seq = params[int(match.group(1)) - 1]
            seq = list(seq) if isinstance(seq, (tuple, list, set)) else [seq]
            out_params.extend(seq)
            return "IN (" + ", ".join("?" for _ in seq) + ")"
        out_params.append(params[int(match.group(4)) - 1])
        return "?"

    text = token_re.sub(_emit, sql)
    return text, tuple(out_params)


class _DictRow(dict):
    """RealDictRow analogue: dict keyed by column, int/slice positional access."""

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class _CompatCursor:
    """pyodbc cursor translating percent-format parameters (%s, %(name)s) to '?'."""

    def __init__(self, cursor, dict_rows: bool = False):
        self._cur = cursor
        self._dict_rows = dict_rows

    @staticmethod
    def _translate(sql, params):
        if params is None:
            return sql, None
        # numbered $n placeholders -> '?', ordering positional params.
        if re.search(r"\$\d+", sql):
            return _translate_dollar(sql, params)
        sentinel = "\x00PCT\x00"
        text = sql.replace("%%", sentinel)
        if isinstance(params, Mapping):
            ordered: list = []

            def _named(match):
                ordered.append(params[match.group(1)])
                return "?"

            text = re.sub(r"%\((\w+)\)s", _named, text)
            return text.replace(sentinel, "%"), tuple(ordered)
        text = re.sub(r"%s", "?", text)
        return text.replace(sentinel, "%"), params

    def _wrap_row(self, row):
        if row is None or not self._dict_rows:
            return row
        cols = [d[0] for d in self._cur.description or ()]
        wrapped = _DictRow(zip(cols, row))
        return wrapped

    def execute(self, sql, params=None, *args):
        sql, params = self._translate(sql, params)
        if params is None:
            self._cur.execute(sql, *args)
        else:
            self._cur.execute(sql, params, *args)
        return self

    def executemany(self, sql, seq_of_params, *args):
        rows = []
        for params in seq_of_params:
            sql_t, params_t = self._translate(sql, params)
            sql = sql_t
            rows.append(params_t)
        self._cur.executemany(sql, rows, *args)
        return self

    def fetchone(self):
        return self._wrap_row(self._cur.fetchone())

    def fetchmany(self, size=None):
        rows = self._cur.fetchmany(size) if size else self._cur.fetchmany()
        return [self._wrap_row(r) for r in rows]

    def fetchall(self):
        return [self._wrap_row(r) for r in self._cur.fetchall()]

    def __iter__(self):
        for row in self._cur:
            yield self._wrap_row(row)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._cur.close()
        return False

    def __getattr__(self, name):
        return getattr(self._cur, name)


class _CompatConnection:
    """Thin wrapper over pyodbc.Connection with DB-API compatibility helpers."""

    def __init__(self, conn):
        self._conn = conn

    def cursor(self, *args, **kwargs):
        factory = kwargs.pop("cursor_factory", None)
        dict_rows = (
            factory is not None
            and "dict" in getattr(factory, "__name__", str(factory)).lower()
        )
        if args or kwargs:  # named/server-side cursors have no pyodbc analogue
            raise RuntimeError("named/server-side cursors are not supported on pyodbc")
        return _CompatCursor(self._conn.cursor(), dict_rows=dict_rows)

    def dict_cursor(self):
        return _CompatCursor(self._conn.cursor(), dict_rows=True)

    # --- async convenience API (dict rows, $n placeholders) ---
    def fetch(self, sql, *params):
        cur = self.dict_cursor()
        try:
            cur.execute(sql, params if params else None)
            return cur.fetchall()
        finally:
            cur.close()

    def fetchrow(self, sql, *params):
        rows = self.fetch(sql, *params)
        return rows[0] if rows else None

    def fetchval(self, sql, *params):
        row = self.fetchrow(sql, *params)
        return next(iter(row.values())) if row else None

    def run(self, sql, *params):
        """asynchronous ``execute`` analogue — returns affected-row count."""
        cur = self.dict_cursor()
        try:
            cur.execute(sql, params if params else None)
            return cur.rowcount
        finally:
            cur.close()

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        return self._conn.close()

    @property
    def autocommit(self):
        return self._conn.autocommit

    @autocommit.setter
    def autocommit(self, value):
        self._conn.autocommit = value

    def set_session(
        self, readonly: bool | None = None, autocommit: bool | None = None, **legacy
    ):
        """DB-API ``set_session`` compatibility method. ``readonly`` is advisory: the
        ported scripts are read-only by construction, and SQL Server has no
        session-wide read-only mode; the flag is recorded for audit only."""
        self.readonly = bool(readonly)
        if autocommit is not None:
            self._conn.autocommit = autocommit

    def set_isolation_level(self, level):
        """pyodbc has no per-connection isolation API; map common levels."""
        mapping = {
            0: None,
            1: "READ UNCOMMITTED",
            2: "READ COMMITTED",
            3: "REPEATABLE READ",
            4: "SERIALIZABLE",
        }
        stmt = (
            mapping.get(level, "READ COMMITTED")
            if isinstance(level, int)
            else str(level)
        )
        if stmt:
            self._conn.cursor().execute(
                f"SET TRANSACTION ISOLATION LEVEL {stmt}"
            ).close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self._conn.commit()
        else:
            self._conn.rollback()
        return False

    def __getattr__(self, name):
        return getattr(self._conn, name)


_SQL_SS_TIMESTAMPOFFSET = -155  # ODBC verbose type for datetimeoffset


def _decode_timestamptz(value):
    """Decode a raw SQL_SS_TIMESTAMPOFFSET struct for pyodbc builds that
    cannot bind ODBC type -155 (breaks SELECTs over datetimeoffset columns)."""
    import struct
    from datetime import datetime, timedelta, timezone

    if value is None:
        return None
    if isinstance(value, str):
        # ISO text fallback if the driver already rendered it
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    year, month, day, hour, minute, second, fraction, tzh, tzm = struct.unpack(
        "<h5HI2h", bytes(value[:20])
    )
    tz = timezone(timedelta(hours=tzh, minutes=tzm))
    return datetime(year, month, day, hour, minute, second, fraction // 1000, tzinfo=tz)


def connect(
    connstr: str | None = None,
    autocommit: bool = False,
    timeout: int = 30,
    database: str | None = None,
    **legacy_kwargs,
):
    """Open a pyodbc connection (compat-wrapped) to SQL Server / Azure SQL.

    ``legacy_kwargs`` swallows legacy-driver connect kwargs that are meaningless
    on ODBC (sslmode, connect_timeout, options, keepalives...). Host/dbname/
    user-style kwargs are NOT accepted — callers must pass a connstring.
    """
    import pyodbc

    timeout = int(legacy_kwargs.pop("connect_timeout", timeout) or timeout)
    dropped = {
        "sslmode",
        "options",
        "keepalives",
        "keepalives_idle",
        "keepalives_interval",
        "keepalives_count",
        "application_name",
        "client_encoding",
        "connect_timeout",
    }
    leftover = {k: v for k, v in legacy_kwargs.items() if k not in dropped}
    if leftover:
        raise RuntimeError(
            f"connect(): unsupported keyword arguments {sorted(leftover)} — "
            "pass an ADO/ODBC connection string instead"
        )

    raw = connstr if connstr else sql_connection_string()
    if isinstance(raw, _CompatConnection):
        return raw
    odbc = to_pyodbc(raw)
    if database:
        if re.search(r"(?i)DATABASE=", odbc):
            odbc = re.sub(r"(?i)DATABASE=[^;]*", f"DATABASE={database}", odbc)
        else:
            odbc += f";DATABASE={database}"
    # AAD token auth: when a token is resolvable and the string carries no
    # SQL credentials, connect via SQL_COPT_SS_ACCESS_TOKEN instead. This is
    # required for servers enforcing 'Azure Active Directory only' auth where
    # 'Authentication=Active Directory Default' (a SqlClient concept) cannot
    # be used by ODBC.
    attrs_before = None
    token = _aad_access_token()
    if token and not re.search(r"(?i)(UID|PWD)=", odbc):
        odbc = re.sub(r"(?i);?Authentication=[^;]*", "", odbc)
        odbc = re.sub(r"(?i);?Trusted_Connection=[^;]*", "", odbc)
        attrs_before = _token_attrs_before(token)
        if "Encrypt=" not in odbc:
            odbc += ";Encrypt=yes"
    conn = (
        pyodbc.connect(
            odbc, timeout=timeout, autocommit=autocommit, attrs_before=attrs_before
        )
        if attrs_before
        else pyodbc.connect(odbc, timeout=timeout, autocommit=autocommit)
    )
    try:
        conn.add_output_converter(_SQL_SS_TIMESTAMPOFFSET, _decode_timestamptz)
    except Exception:
        pass
    return _CompatConnection(conn)


def try_sql_connection_string(env: str | None = None) -> str:
    """Like ``sql_connection_string`` but returns "" instead of raising."""
    try:
        return sql_connection_string(env)
    except RuntimeError:
        return ""


class _SqlErrors:
    """Lazy proxy so ``except sql_errors.IntegrityError`` resolves pyodbc only
    when an exception is actually being handled."""

    def __getattr__(self, name):
        import pyodbc

        if name in (
            "IntegrityError",
            "UniqueViolation",
            "CheckViolation",
            "ForeignKeyViolation",
            "NotNullViolation",
        ):
            return pyodbc.IntegrityError
        if name in (
            "ProgrammingError",
            "RaiseException",
            "UndefinedTable",
            "UndefinedColumn",
            "SyntaxError",
        ):
            return pyodbc.ProgrammingError
        if name in (
            "OperationalError",
            "InterfaceError",
            "InternalError",
            "DataError",
            "DatabaseError",
            "Error",
            "Warning",
        ):
            return getattr(pyodbc, name, pyodbc.Error)
        return getattr(pyodbc, name, pyodbc.Error)


sql_errors = _SqlErrors()


def sql_cmd() -> str:
    """Resolve the sqlcmd (or go-sqlcmd) binary name/path."""
    for candidate in ("sqlcmd", "go-sqlcmd", "sqlcmd.exe"):
        found = shutil.which(candidate)
        if found:
            return found
    return "sqlcmd"
