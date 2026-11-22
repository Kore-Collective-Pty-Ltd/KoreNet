"""SQL Server connections for evidence persistence and SELECT-only provenance."""

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext


def connection_string(explicit: str = "", *, read_only: bool = False) -> str:
    name = (
        "KORENET_SQL_READ_CONNECTION_STRING"
        if read_only
        else "KORENET_SQL_CONNECTION_STRING"
    )
    return explicit or os.environ.get(name, "").strip()


DEFAULT_ODBC_DRIVER = "ODBC Driver 18 for SQL Server"


def with_driver(material: str) -> str:
    """ADO.NET-style strings from Key Vault carry no Driver=; pyodbc needs one."""
    if any(part.strip().lower().startswith("driver=") for part in material.split(";")):
        return material
    driver = (
        os.environ.get("KORENET_SQL_ODBC_DRIVER", "").strip() or DEFAULT_ODBC_DRIVER
    )
    return f"Driver={{{driver}}};{material}"


def exact_amount(value) -> Decimal:
    try:
        amount = Decimal(str(value))
        with localcontext() as context:
            context.prec = 50
            scaled = amount.quantize(Decimal("0.000001"))
        if (
            not amount.is_finite()
            or scaled != amount
            or amount.copy_abs() >= Decimal("1e32")
        ):
            raise ValueError("amount cannot be stored exactly as decimal(38,6)")
        return scaled
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("amount cannot be stored exactly as decimal(38,6)") from exc


def timestamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("an offset-aware source timestamp is required")
    return value.isoformat(timespec="microseconds")


@contextmanager
def connect(material: str, *, read_only: bool = False):
    if not material:
        raise RuntimeError("SQL Server datastore not configured")
    import pyodbc

    connection = pyodbc.connect(with_driver(material), timeout=10, autocommit=False)
    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;"
            )
            cursor.execute("SELECT DB_NAME()")
            if cursor.fetchone()[0] != "KoreNetProd":
                raise RuntimeError("canonical SQL Server database unavailable")
            if read_only:
                cursor.execute(
                    """
                    SELECT permission_name FROM sys.fn_my_permissions(NULL, 'DATABASE')
                    WHERE permission_name IN ('CONTROL', 'ALTER', 'TAKE OWNERSHIP',
                        'INSERT', 'UPDATE', 'DELETE', 'CREATE TABLE', 'ALTER ANY USER',
                        'ALTER ANY ROLE', 'IMPERSONATE ANY USER', 'EXECUTE')
                    """
                )
                if cursor.fetchall():
                    raise RuntimeError(
                        "read-only SQL principal has database write authority"
                    )
                for relation in (
                    "ledger.LedgerEntries",
                    "fabric.linked_bank_accounts",
                    "fabric.Vaults",
                    "fabric.VaultBalances",
                    "railsync.bank_shadow_ledger",
                    "railsync.bank_ledger_sync",
                    "railsync.bank_reconciliation",
                    "railsync.bank_vault_binding",
                ):
                    cursor.execute(
                        """
                        SELECT permission_name FROM sys.fn_my_permissions(?, 'OBJECT')
                        WHERE permission_name IN ('CONTROL', 'ALTER', 'TAKE OWNERSHIP',
                            'INSERT', 'UPDATE', 'DELETE')
                        """,
                        (relation,),
                    )
                    if cursor.fetchall():
                        raise RuntimeError(
                            "read-only SQL principal has object write authority"
                        )
        finally:
            cursor.close()
        yield Session(connection)
        if read_only:
            connection.rollback()
        else:
            connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


class Session:
    def __init__(self, connection):
        self._connection = connection

    @contextmanager
    def cursor(self):
        cursor = self._connection.cursor()
        try:
            yield cursor
        finally:
            cursor.close()
