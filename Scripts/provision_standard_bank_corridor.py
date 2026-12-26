#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Confirm hub FNB -> Standard Bank corridor definition and corridor bank provision."""

from __future__ import annotations

import argparse
import json
import os
import sys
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

from korenet_infrastructure.sovereign.standard_bank_corridor_provision import (  # noqa: E402
    provision_standard_bank_corridor,
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Standard Bank corridor provision confirm"
    )
    parser.add_argument(
        "--config",
        default=str(
            REPO
            / "config"
            / "vaults"
            / "emergency-payroll-sovereign-vault-pairing.yaml"
        ),
    )
    parser.add_argument(
        "--apply-yaml", action="store_true", help="Force corridor state ACTIVE in YAML"
    )
    parser.add_argument("--output-json", default="")
    args = parser.parse_args()

    os.environ.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(REPO / "deployments" / "sovereign_evidence"),
    )

    result = provision_standard_bank_corridor(
        config_path=Path(args.config),
        env=os.environ,
        apply_yaml=args.apply_yaml,
    )

    payload = {
        "success": result.success,
        "provision_id": result.provision_id,
        "pairing_id": result.pairing_id,
        "hub_vault_id": result.hub_vault_id,
        "corridor_vault_id": result.corridor_vault_id,
        "hub_state": result.hub_state,
        "corridor_state": result.corridor_state,
        "bank_provision_status": result.bank_provision_status,
        "hub_to_corridor_defined": result.hub_to_corridor_defined,
        "checks": result.checks,
        "failures": result.failures,
        "evidence_pack_dir": result.evidence_pack_dir,
    }
    print(json.dumps(payload, indent=2))
    if args.output_json:
        Path(args.output_json).write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )
    return 0 if result.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
