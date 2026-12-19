<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply db/migrations/20260527_identifier_sync_searchable.sql to korenet_persistence."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    IDENTIFIER_SYNC_MIGRATION_ID,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
    sync_ledger_database_name,
)

MIGRATION_SQL = (
    REPO_ROOT / "db" / "migrations" / "20260527_identifier_sync_searchable.sql"
)


def apply() -> dict:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_sql_connection_string,
    )

    conn_str = normalize_sql_connection_string(
        os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    )
    if not conn_str:
        raise RuntimeError("Set KORENET_PG_CONNECTION_STRING")
    os.environ["KORENET_PG_CONNECTION_STRING"] = conn_str

    conn = pyodbc_connect(conn_str, database=sync_ledger_database_name())
    conn.autocommit = False
    cur = conn.cursor()
    try:
        cur.execute(MIGRATION_SQL.read_text(encoding="utf-8"))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return {
        "migrationId": IDENTIFIER_SYNC_MIGRATION_ID,
        "applied": True,
        "source": str(MIGRATION_SQL),
        "database": sync_ledger_database_name(),
    }


def main() -> int:
    print(json.dumps(apply(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
=======
#!/usr/bin/env python3
"""Apply db/migrations/20260527_identifier_sync_searchable.sql to korenet_persistence."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.persistence.identifier_schema import (  # noqa: E402
    IDENTIFIER_SYNC_MIGRATION_ID,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    pyodbc_connect,
    sync_ledger_database_name,
)

MIGRATION_SQL = (
    REPO_ROOT / "db" / "migrations" / "20260527_identifier_sync_searchable.sql"
)


def apply() -> dict:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        normalize_sql_connection_string,
    )

    conn_str = normalize_sql_connection_string(
        os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    )
    if not conn_str:
        raise RuntimeError("Set KORENET_PG_CONNECTION_STRING")
    os.environ["KORENET_PG_CONNECTION_STRING"] = conn_str

    conn = pyodbc_connect(conn_str, database=sync_ledger_database_name())
    conn.autocommit = False
    cur = conn.cursor()
    try:
        cur.execute(MIGRATION_SQL.read_text(encoding="utf-8"))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

    return {
        "migrationId": IDENTIFIER_SYNC_MIGRATION_ID,
        "applied": True,
        "source": str(MIGRATION_SQL),
        "database": sync_ledger_database_name(),
    }


def main() -> int:
    print(json.dumps(apply(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
