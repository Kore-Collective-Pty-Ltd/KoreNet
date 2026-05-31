"""One-off: emit postgresql:// URI for asyncpg from ADO KV secret (no values logged)."""
from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import quote_plus

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.persistence.pg_database import _parse_connection_string  # noqa: E402

ado = os.environ.get("ADO_PG", "").strip()
if not ado:
    raise SystemExit("ADO_PG missing")

params = _parse_connection_string(ado)
mapping = {
    "database": "dbname",
    "username": "user",
    "server": "host",
    "ssl mode": "sslmode",
}
normalized: dict[str, str] = {}
for key, value in params.items():
    if key in {"trust server certificate", "trust_server_certificate"}:
        continue
    mapped = mapping.get(key, key)
    if mapped not in {"host", "port", "dbname", "user", "password", "sslmode"}:
        continue
    if mapped == "sslmode":
        value = value.lower()
    normalized[mapped] = value

normalized["dbname"] = "korenet_persistence"
uri = (
    f"postgresql://{quote_plus(normalized['user'])}:{quote_plus(normalized['password'])}"
    f"@{normalized['host']}:{normalized.get('port', '5432')}/{normalized['dbname']}"
    f"?sslmode={normalized.get('sslmode', 'require')}"
)
print(uri)
