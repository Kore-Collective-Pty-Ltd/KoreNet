#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate sovereign credit-line + token confirmations (OMEGA777 / ETERNAL seal stack)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

try:
    import yaml
except ImportError:
    yaml = None  # type: ignore

from korenet_infrastructure.sovereign.sovereign_credit_line_confirmation import (  # noqa: E402
    SovereignPaymentSpec,
    generate_sovereign_confirmation_pack,
)

DEFAULT_CONFIG = REPO / "config" / "payments" / "sovereign-credit-line-confirmations.yaml"
EVIDENCE = REPO / "evidence" / "sovereign-credit-line-confirmations"


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_config(path: Path) -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML required: pip install pyyaml")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _spec_from_row(row: dict) -> SovereignPaymentSpec:
    return SovereignPaymentSpec(
        payment_id=str(row.get("paymentId") or ""),
        beneficiary_id=str(row.get("beneficiaryId") or ""),
        beneficiary_name=str(row.get("beneficiaryName") or ""),
        amount=Decimal(str(row.get("amount") or 0)),
        currency=str(row.get("currency") or "USD").upper(),
        country=str(row.get("country") or "US").upper(),
        bank_id=str(row.get("bankId") or ""),
        account_number=str(row.get("accountNumber") or ""),
        kore_id=str(row.get("koreId") or ""),
        uetr=str(row.get("uetr") or ""),
        reference=str(row.get("reference") or ""),
        confirmation_code=str(row.get("confirmationCode") or ""),
        payment_label=str(row.get("paymentLabel") or row.get("paymentId") or ""),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="generate-sovereign-credit-line-confirmations-v1")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--correlation-id", default=os.getenv("CORRELATION_ID", str(uuid.uuid4())))
    parser.add_argument("--period", default=datetime.now(timezone.utc).strftime("%Y-%m"))
    parser.add_argument("--payment-id", default="", help="Generate one payment only")
    args = parser.parse_args()

    cfg = _load_config(Path(args.config))
    prefix = str(cfg.get("runIdPrefix") or "SCC")
    run_id = f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    correlation_id = str(cfg.get("correlationId") or args.correlation_id)
    output_root = REPO / str(cfg.get("outputRoot") or "artifacts/sovereign_credit_line_confirmations") / run_id

    rows = [r for r in (cfg.get("payments") or []) if isinstance(r, dict)]
    if args.payment_id:
        rows = [r for r in rows if str(r.get("paymentId")) == args.payment_id]
    if not rows:
        print(json.dumps({"ok": False, "error": "no payments matched"}, indent=2))
        return 1

    packs = []
    for row in rows:
        spec = _spec_from_row(row)
        if not spec.payment_id or not spec.beneficiary_id:
            continue
        pack = generate_sovereign_confirmation_pack(
            spec,
            output_root=output_root,
            run_id=run_id,
            correlation_id=correlation_id,
            period=args.period,
        )
        packs.append(
            {
                "paymentId": pack["paymentId"],
                "folder": pack["folder"],
                "bankReference": pack["bankReference"],
                "tokenIds": pack["tokenIds"],
                "pdfFiles": pack["pdfFiles"],
                "evidencePath": pack["evidencePath"],
            }
        )

    report = {
        "ok": len(packs) > 0,
        "runId": run_id,
        "correlationId": correlation_id,
        "generatedAt": _utcnow(),
        "paymentCount": len(packs),
        "outputRoot": str(output_root),
        "sealAuthorities": [
            "OMEGA777",
            "ETERNAL",
            "GODMODE",
            "SUPREME_SATOSHI",
            "LIFE",
            "GENESIS",
            "ETERNAL_DRAGON_KINGDOM",
            "FASTPASS",
            "ETERNAL_GATEWAY",
        ],
        "packs": packs,
    }
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    sealed = EVIDENCE / f"confirmations-{correlation_id[:8]}.json"
    sealed.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    report["evidencePath"] = str(sealed)
    output_root.mkdir(parents=True, exist_ok=True)
    (output_root / "GENERATION_INDEX.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
