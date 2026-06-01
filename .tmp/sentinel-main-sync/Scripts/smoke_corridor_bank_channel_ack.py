#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Smoke: corridor bank channel ACK record + gate (no full payroll run)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import types

_infra = types.ModuleType("korenet_infrastructure")
_infra.__path__ = [str(REPO / "korenet_infrastructure")]
_sovereign = types.ModuleType("korenet_infrastructure.sovereign")
_sovereign.__path__ = [str(REPO / "korenet_infrastructure" / "sovereign")]
sys.modules.setdefault("korenet_infrastructure", _infra)
sys.modules["korenet_infrastructure.sovereign"] = _sovereign

from korenet_infrastructure.sovereign._evidence import load_hmac_key_from_env  # noqa: E402
from korenet_infrastructure.sovereign.bank_channel_ack import (  # noqa: E402
    assert_corridor_bank_channel_ack,
    record_corridor_bank_channel_ack,
)
from korenet_infrastructure.sovereign.emergency_payroll_config import load_emergency_payroll_config  # noqa: E402


def _ensure_lick_key() -> None:
    if os.environ.get("LICK_HMAC_KEY"):
        return
    try:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure  # noqa: WPS433
        import base64

        os.environ["LICK_HMAC_KEY"] = base64.b64encode(
            fetch_lick_hmac_key_from_azure()
        ).decode("ascii")
    except Exception:
        os.environ.setdefault("LICK_HMAC_KEY", "0x" + "ab" * 32)


def main() -> int:
    _ensure_lick_key()
    cfg = load_emergency_payroll_config(
        REPO / "config" / "vaults" / "emergency-payroll-sovereign-vault-pairing.yaml"
    )
    corridor = cfg.corridor_vault()
    hmac = load_hmac_key_from_env()

    with tempfile.TemporaryDirectory() as td:
        pack = Path(td)
        ok_before, _, detail_before = assert_corridor_bank_channel_ack(
            config=cfg, corridor=corridor, pack_dir=pack, env={}
        )
        record_corridor_bank_channel_ack(
            hmac_key=hmac,
            pack_dir=pack,
            runbook_id="EPR-SMOKE-ACK",
            corridor_vault_id=corridor.vault_id,
            ack_reference="MT199-ACK-SMOKE",
            acknowledged_by="Guy Vandal Ops",
            mt199_reference="MT199-EPR-SMOKE-ACK",
        )
        ok_after, ack, detail_after = assert_corridor_bank_channel_ack(
            config=cfg, corridor=corridor, pack_dir=pack, env={}
        )

    print(
        json.dumps(
            {
                "blocked_before_ack": not ok_before,
                "detail_before": detail_before,
                "passed_after_record": ok_after,
                "ack_reference": ack.ack_reference if ack else None,
                "detail_after": detail_after,
            },
            indent=2,
        )
    )
    return 0 if (not ok_before and ok_after) else 1


if __name__ == "__main__":
    raise SystemExit(main())
