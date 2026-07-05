#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Attest multi-currency payroll funding minimums (ZAR/USD/EUR/GBP)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.sovereign.payroll_funding_attestation import (  # noqa: E402
    attest_payroll_funding,
    verify_payroll_funding_attestation,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="attest-payroll-funding-multicurrency-v1")
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--config", default=str(REPO / "config" / "payments" / "payroll-funding-minimums.yaml"))
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--no-env-update", action="store_true")
    args = parser.parse_args()

    if args.verify_only:
        ok, errors = verify_payroll_funding_attestation()
        report = {"ok": ok, "errors": errors}
        print(json.dumps(report, indent=2))
        return 0 if ok else 2

    result = attest_payroll_funding(
        correlation_id=args.correlation_id,
        config_path=Path(args.config),
        update_env=not args.no_env_update,
    )
    report = {
        "ok": result.ok,
        "correlationId": result.correlation_id,
        "attestedAt": result.attested_at,
        "evidencePath": result.evidence_path,
        "failures": result.failures,
        "currencies": [
            {
                "currency": c.currency,
                "minimum": c.minimum,
                "attested": c.attested,
                "vaultId": c.vault_id,
                "ok": c.ok,
            }
            for c in result.currencies
        ],
        "envUpdates": result.env_updates,
        "lick": result.lick,
    }
    print(json.dumps(report, indent=2))
    return 0 if result.ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
