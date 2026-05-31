#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Retry liquidity-bridge only against stable korenet-api port-forward."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from execute_run import call, CORRELATION_ID, KRAKEN_DEPOSIT

BASE = os.getenv("KORENET_API_URL", "http://127.0.0.1:18088")
import execute_run

execute_run.BASE = BASE

lb_body = {
    "SourceBridge": "vale",
    "Currency": "USDT",
    "Network": "ERC20",
    "Amount": 10000,
    "ToAddress": KRAKEN_DEPOSIT,
    "ApprovedExecution": True,
    "Signers": ["bryan-maiden", "general-benjii"],
}
phase = call("POST", "/api/transfer/liquidity-bridge-crypto-transfer", lb_body)
print(json.dumps({"correlationId": CORRELATION_ID, "liquidity_bridge": phase}, indent=2))
sys.exit(0 if phase.get("status") == 200 and phase.get("body", {}).get("success") else 1)
