#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_50btc_ovex_live_production.py","sha256BeforeConversion":"3fd7853ef2a6310ed14304c686f91e4c9d1c88098b3cd377c06f8a9b3c73f120","candidates":[{"field":"purpose","line":142,"literalType":"string","value":"OVEX Deposit - AI Crypto Funding","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":140,"reason":"Symbol reference; binding and value require source review"},{"field":"amountBTC","line":173,"reason":"Symbol reference; binding and value require source review"},{"field":"amount","line":384,"reason":"Symbol reference; binding and value require source review"},{"field":"amount","line":405,"reason":"Symbol reference; binding and value require source review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
