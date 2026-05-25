#!/usr/bin/env python3
"""Set FABRIC_DB_CONN from korenet-secrets and run migration orchestration."""
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def load_fabric_conn() -> str:
    for ns in ("default", "korenet"):
        r = subprocess.run(
            ["kubectl", "get", "secret", "korenet-secrets", "-n", ns, "-o", "json"],
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            continue
        data = json.loads(r.stdout)["data"]
        for key in (
            "ConnectionStrings__FabricDb",
            "postgres-connection-string",
            "database-connection-string",
        ):
            if key in data:
                return base64.b64decode(data[key]).decode()
    raise RuntimeError(
        "Could not load postgres connection from korenet-secrets "
        "(tried ConnectionStrings__FabricDb, postgres-connection-string, database-connection-string)"
    )


def main() -> int:
    os.environ["FABRIC_DB_CONN"] = load_fabric_conn()
    cmd = [sys.executable, str(REPO / "Scripts" / "run_migration_orchestration.py"), *sys.argv[1:]]
    return subprocess.call(cmd, cwd=str(REPO))


if __name__ == "__main__":
    raise SystemExit(main())
