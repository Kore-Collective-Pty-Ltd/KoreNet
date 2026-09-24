#!/usr/bin/env python3
"""One-shot: bootstrap GFO-36 Pappas env, mTLS, approve UETR, execute Citi PACS.008."""
from __future__ import annotations

import os
import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
UETR = "9c45120d-50b4-4df3-be7f-b89b72c5d8a1"
KORE_ID = "KID-TXN-7459d9d5-aee2-4b64-a7a3-318e14e2708d"


def main() -> int:
    os.chdir(REPO)
    sys.path.insert(0, str(REPO))

    spec = spec_from_file_location(
        "bootstrap_pappas_gfo36_env",
        REPO / "Scripts/citibank/bootstrap_pappas_gfo36_env.py",
    )
    boot = module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(boot)
    loaded = boot.apply_bootstrap()
    print("=== bootstrap_pappas_gfo36 (full sovereign + mTLS) ===")
    print(loaded)

    seed = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts/citibank/seed_citibank_pacs008_sync_gates.py"),
            "--uetr",
            UETR,
            "--correlation-id",
            os.environ.get("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521"),
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO),
        env=os.environ.copy(),
    )
    print("=== seed_sync_gates ===")
    print(seed.stdout or seed.stderr)
    if seed.returncode != 0:
        print(seed.stderr, file=sys.stderr)
        return seed.returncode

    from korenet_infrastructure.banking_rails.base import BankingRailType
    from korenet_infrastructure.banking_rails.citibank_connector import CitibankConnector

    conn = CitibankConnector(rail_type=BankingRailType.SWIFT_PACS008)
    creds = {
        "citibank_client_id": os.environ.get("CITIBANK_CLIENT_ID", ""),
        "citibank_client_secret": os.environ.get("CITIBANK_CLIENT_SECRET", ""),
        "citibank_api_key": os.environ.get("CITIBANK_API_KEY", ""),
        "operator_approval_secret": os.environ.get("CITIBANK_OPERATOR_APPROVAL_SECRET", ""),
    }
    oauth_ok = bool(creds["citibank_client_id"]) and conn.connect(creds)
    health = conn.health_check()
    print(
        "=== oauth_probe ===",
        "connected",
        oauth_ok,
        "status",
        health.get("connectivity_status"),
        "mtls",
        health.get("mtls_superadmin_universal"),
    )

    ap = subprocess.run(
        [
            sys.executable,
            str(REPO / "Scripts/citibank/approve_citibank_pacs008_1b_elaine_papa.py"),
            "--uetr",
            UETR,
            "--kore-id",
            KORE_ID,
            "--valid-for-minutes",
            "60",
        ],
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )
    print("=== approve ===")
    print(ap.stdout)
    if ap.returncode != 0:
        print(ap.stderr, file=sys.stderr)
        return ap.returncode
    for line in ap.stdout.splitlines():
        if line.startswith("export CITIBANK_"):
            key, _, val = line[len("export ") :].partition("=")
            os.environ[key] = val.strip().strip("'")

    print("=== execute ===")
    return subprocess.call(
        [sys.executable, str(REPO / "Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py")],
        cwd=str(REPO),
        env=os.environ.copy(),
    )


if __name__ == "__main__":
    raise SystemExit(main())
