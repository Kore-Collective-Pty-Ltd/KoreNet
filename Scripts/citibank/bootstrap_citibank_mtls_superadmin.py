#!/usr/bin/env python3
"""
Bootstrap Citibank CitiConnect mTLS using KoreNet SUPERADMIN universal certificate.

Loads PEM from Azure Key Vault (default: koreconfigsa / bryan-korenet-superadmin-mtls-*),
arms sovereign + mTLS override flags, validates PEM load, and optionally probes OAuth.
Does not log certificate or key material.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.banking_rails.base import BankingRailType  # noqa: E402
from korenet_infrastructure.banking_rails.citibank_connector import CitibankConnector  # noqa: E402
from korenet_mtls_config import (  # noqa: E402
    get_mtls_manager,
    load_superadmin_mtls_into_environ,
    reload_mtls_manager,
)


def _arm_sovereign_env() -> Dict[str, Any]:
    _citibank_dir = Path(__file__).resolve().parent
    if str(_citibank_dir) not in sys.path:
        sys.path.insert(0, str(_citibank_dir))
    from citibank_sovereign_stack import arm_full_sovereign_stack  # noqa: WPS433

    return arm_full_sovereign_stack(load_mtls=False)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bootstrap CitiConnect SUPERADMIN mTLS")
    parser.add_argument("--vault", default=os.environ.get("KORENET_MTLS_KEYVAULT_NAME", "koreconfigsa"))
    parser.add_argument(
        "--cert-secret",
        default=os.environ.get(
            "KORENET_SUPERADMIN_MTLS_CERT_SECRET", "bryan-korenet-superadmin-mtls-cert"
        ),
    )
    parser.add_argument(
        "--key-secret",
        default=os.environ.get(
            "KORENET_SUPERADMIN_MTLS_KEY_SECRET", "bryan-korenet-superadmin-mtls-key"
        ),
    )
    parser.add_argument("--probe-oauth", action="store_true", help="Attempt CitiConnect OAuth after load")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    if args.probe_oauth:
        from importlib.util import module_from_spec, spec_from_file_location

        _boot_spec = spec_from_file_location(
            "bootstrap_pappas_gfo36_env",
            REPO_ROOT / "Scripts/citibank/bootstrap_pappas_gfo36_env.py",
        )
        _boot = module_from_spec(_boot_spec)
        assert _boot_spec.loader
        _boot_spec.loader.exec_module(_boot)
        _boot.apply_bootstrap()

    sovereign = _arm_sovereign_env()
    reload_mtls_manager()
    loaded = load_superadmin_mtls_into_environ(
        vault_name=args.vault,
        cert_secret=args.cert_secret,
        key_secret=args.key_secret,
    )
    mgr = get_mtls_manager()
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "fullSovereignStack": sovereign,
        "mtlsLoaded": mgr.is_loaded,
        "keyVaultBootstrap": loaded,
        "vault": args.vault,
        "certSecret": args.cert_secret,
        "keySecret": args.key_secret,
        "sovereignOverride": os.environ.get("KORENET_SOVEREIGN_STACK_OVERRIDE"),
        "mtlsSuperadminOverride": os.environ.get("KORENET_MTLS_SUPERADMIN_OVERRIDE"),
        "citibankMtlsRequired": os.environ.get("CITIBANK_MTLS_REQUIRED"),
        "authUrl": os.environ.get("CITIBANK_AUTH_URL"),
        "apiBaseUrl": os.environ.get("CITIBANK_API_BASE_URL"),
        "mtlsStatus": mgr.status(),
    }

    if args.probe_oauth:
        connector = CitibankConnector(rail_type=BankingRailType.SWIFT_PACS008)
        creds = {
            "citibank_client_id": os.environ.get("CITIBANK_CLIENT_ID", ""),
            "citibank_client_secret": os.environ.get("CITIBANK_CLIENT_SECRET", ""),
            "citibank_api_key": os.environ.get("CITIBANK_API_KEY", ""),
        }
        report["oauthProbe"] = {
            "attempted": bool(creds["citibank_client_id"]),
            "connected": connector.connect(creds) if creds["citibank_client_id"] else False,
            "health": connector.health_check(),
        }

    out_path = args.out or (
        REPO_ROOT
        / "artifacts"
        / "citibank_pacs008"
        / f"mtls_bootstrap_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"ok": mgr.is_loaded, "report": str(out_path)}, indent=2))
    return 0 if mgr.is_loaded else 1


if __name__ == "__main__":
    raise SystemExit(main())
