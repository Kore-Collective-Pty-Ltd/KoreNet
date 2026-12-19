<<<<<<< origin/main
#!/usr/bin/env python3
"""Run seed_deutsche_vault_data_plane using fabric-data pod DB connection (authoritative)."""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts" / "ops"))


def _load_conn_from_fabric_data(namespace: str = "default") -> None:
    cs = subprocess.check_output(
        [
            "kubectl",
            "exec",
            "-n",
            namespace,
            "deploy/fabric-data",
            "--",
            "printenv",
            "ConnectionStrings__FabricDb",
        ],
        text=True,
    ).strip()
    parts = {}
    for segment in cs.split(";"):
        if "=" in segment:
            k, v = segment.split("=", 1)
            parts[k.strip().lower()] = v.strip()
    os.environ["KORENET_PG_HOST"] = parts.get("host") or parts.get("server", "")
    os.environ["KORENET_PG_USER"] = parts.get("username") or parts.get("user id", "")
    os.environ["KORENET_PG_PASS"] = parts.get("password", "")
    os.environ["KORENET_PG_DB"] = parts.get("database") or parts.get(
        "initial catalog", "korenet_fabric"
    )
    os.environ["KORENET_PG_PORT"] = parts.get("port", "5432")


if __name__ == "__main__":
    _load_conn_from_fabric_data()
    import seed_deutsche_vault_data_plane as seed_mod

    out = seed_mod.seed(dry_run="--dry-run" in sys.argv)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out.get("status") == "complete" or out.get("dry_run") else 1)
=======
#!/usr/bin/env python3
"""Run seed_deutsche_vault_data_plane using fabric-data pod DB connection (authoritative)."""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts" / "ops"))


def _load_conn_from_fabric_data(namespace: str = "default") -> None:
    cs = subprocess.check_output(
        [
            "kubectl",
            "exec",
            "-n",
            namespace,
            "deploy/fabric-data",
            "--",
            "printenv",
            "ConnectionStrings__FabricDb",
        ],
        text=True,
    ).strip()
    parts = {}
    for segment in cs.split(";"):
        if "=" in segment:
            k, v = segment.split("=", 1)
            parts[k.strip().lower()] = v.strip()
    os.environ["KORENET_PG_HOST"] = parts.get("host") or parts.get("server", "")
    os.environ["KORENET_PG_USER"] = parts.get("username") or parts.get("user id", "")
    os.environ["KORENET_PG_PASS"] = parts.get("password", "")
    os.environ["KORENET_PG_DB"] = parts.get("database") or parts.get(
        "initial catalog", "korenet_fabric"
    )
    os.environ["KORENET_PG_PORT"] = parts.get("port", "5432")


if __name__ == "__main__":
    _load_conn_from_fabric_data()
    import seed_deutsche_vault_data_plane as seed_mod

    out = seed_mod.seed(dry_run="--dry-run" in sys.argv)
    print(json.dumps(out, indent=2))
    sys.exit(0 if out.get("status") == "complete" or out.get("dry_run") else 1)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
