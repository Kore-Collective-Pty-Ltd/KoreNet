#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Resolve all sovereign vault pairings from YAML config and seal LICK evidence."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types  # noqa: E402

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign.vault_pairing_resolver import (  # noqa: E402
    resolve_all_vault_pairings,
    update_dotenv_resolution_flags,
)


def _resolve_lick_key() -> None:
    if os.environ.get("LICK_HMAC_KEY"):
        return
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure
        import base64

        os.environ["LICK_HMAC_KEY"] = base64.b64encode(fetch_lick_hmac_key_from_azure()).decode("ascii")
    except Exception:
        if os.environ.get("KORE_LICK_HMAC_KEY"):
            os.environ["LICK_HMAC_KEY"] = os.environ["KORE_LICK_HMAC_KEY"]


def _bootstrap_secrets() -> dict:
    try:
        scripts = REPO / "Scripts"
        if str(scripts) not in sys.path:
            sys.path.insert(0, str(scripts))
        from load_pnr_env_from_koreconfigsa import load_pnr_env_from_koreconfigsa

        return {"status": "OK", "detail": load_pnr_env_from_koreconfigsa()}
    except Exception as exc:
        return {"status": "WARN", "detail": str(exc)}


def main() -> int:
    parser = argparse.ArgumentParser(description="resolve-all-vault-pairings-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--skip-api", action="store_true", help="Local YAML validation + evidence only")
    parser.add_argument("--no-dotenv", action="store_true", help="Do not write PAYROLL_VAULT_PAIRINGS_RESOLVED to .env")
    args = parser.parse_args()

    try:
        from korenet_infrastructure.sovereign.payroll_quorum_approval import load_dotenv

        load_dotenv()
    except Exception:
        pass

    secrets = _bootstrap_secrets()
    _resolve_lick_key()
    os.environ.setdefault("KORENET_SOVEREIGN_EVIDENCE_DIR", str(REPO / "evidence" / "customer-visible-go-live"))
    os.environ.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")

    report = resolve_all_vault_pairings(
        correlation_id=args.correlation_id,
        env=dict(os.environ),
        skip_api=args.skip_api,
    )

    artifact_dir = REPO / "artifacts" / "vault-pairing-resolution"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = artifact_dir / "vault-pairings-resolved-latest.json"
    payload = {
        "ok": report.ok,
        "correlationId": report.correlation_id,
        "resolvedCount": report.resolved_count,
        "failedCount": report.failed_count,
        "skippedCount": report.skipped_count,
        "primaryChain": report.primary_chain,
        "evidencePackDir": report.evidence_pack_dir,
        "failures": report.failures,
        "secretsBootstrap": secrets,
        "resolutions": [
            {
                "pairingId": r.pairing_id,
                "fromVaultId": r.from_vault_id,
                "toVaultId": r.to_vault_id,
                "status": r.status,
                "apiOk": r.api_ok,
            }
            for r in report.resolutions
        ],
    }
    artifact_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if report.ok and not args.no_dotenv:
        env_path = REPO / ".env"
        update_dotenv_resolution_flags(env_path, args.correlation_id)
        for key in ("PAYROLL_VAULT_PAIRINGS_RESOLVED", "PAYROLL_VAULT_PAIRING_RESOLUTION_ID"):
            os.environ[key] = "1" if key.endswith("RESOLVED") else args.correlation_id

    print(json.dumps(payload, indent=2))
    return 0 if report.ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
