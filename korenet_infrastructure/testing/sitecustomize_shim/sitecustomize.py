"""Test-only shim: when a pytest fixture spawns a child Python process that
opens Azure SQL itself (plain ``pyodbc.connect(dsn)``), prepend this directory
to the child's PYTHONPATH and set ``KORENET_AZURE_SQL_TOKEN_SHIM=1`` so the
child's connections receive the Entra access token. Never shipped in images."""

import os

if os.environ.get("KORENET_AZURE_SQL_TOKEN_SHIM") == "1":
    try:
        import pyodbc

        from korenet_infrastructure.testing.azure_sql import needs_token, token_attrs

        _original = pyodbc.connect

        def _connect(*args, **kwargs):
            dsn = args[0] if args else kwargs.get("connstring", "")
            if isinstance(dsn, str) and "(localdb)" in dsn.lower():
                raise ValueError(
                    "Azure SQL is required for real-SQL tests; LocalDB is not supported"
                )
            if (
                isinstance(dsn, str)
                and needs_token(dsn)
                and "attrs_before" not in kwargs
            ):
                kwargs["attrs_before"] = token_attrs()
            return _original(*args, **kwargs)

        pyodbc.connect = _connect
    except Exception:  # pragma: no cover - a missing driver surfaces in the test itself
        pass
