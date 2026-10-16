"""pyodbc connect using a pre-fetched AAD token (avoids DefaultAzureCredential
calling out to az CLI mid-transaction, which intermittently times out)."""
import os, struct
import pyodbc

_TOKEN_ATTR = 1256

def connect(autocommit=False):
    import pathlib
    token = (pathlib.Path(__file__).resolve().parent.parent / ".tmp" / "aztok.txt").read_text().strip()
    cs = ("Driver={ODBC Driver 17 for SQL Server};"
          "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
          "Database=KoreNetProd;Encrypt=yes;TrustServerCertificate=no")
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return pyodbc.connect(
        cs,
        attrs_before={_TOKEN_ATTR: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)},
        autocommit=autocommit,
        timeout=30,
    )
