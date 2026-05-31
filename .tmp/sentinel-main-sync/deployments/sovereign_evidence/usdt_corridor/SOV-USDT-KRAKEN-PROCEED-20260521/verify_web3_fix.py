#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Smoke-test liquidity-bridge: placeholder error must not appear."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "SOV-USDT-KRAKEN-RUN-20260521"))
import execute_run as er

er.CORRELATION_ID = "SOV-USDT-KRAKEN-PROCEED-20260521"
er.BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

lb = er.call(
    "POST",
    "/api/transfer/liquidity-bridge-crypto-transfer",
    {
        "SourceBridge": "vale",
        "Currency": "USDT",
        "Network": "ERC20",
        "Amount": 10000,
        "ToAddress": "0x365a49ce18f1aea1e883c8b50695589211055787",
        "ApprovedExecution": True,
        "Signers": ["bryan-maiden", "general-benjii"],
    },
)
body = lb.get("body") if isinstance(lb.get("body"), dict) else {}
err = str(body.get("error", ""))
placeholder = "${ETHEREUM_PRIVATE_KEY}" in err
out = {
    "status": lb.get("status"),
    "success": body.get("success"),
    "error": err[:500] if err else None,
    "web3PlaceholderResolved": not placeholder,
    "transferId": body.get("transferId"),
}
print(json.dumps(out, indent=2))
sys.exit(0 if not placeholder else 1)
