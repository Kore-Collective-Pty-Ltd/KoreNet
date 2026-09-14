#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_4x1_7t_fixed_lick.py","sha256BeforeConversion":"7ca467502d75b9decaa1f3b6ae90d8a96e1f2f89ba1260200a78ffa9db639a52","candidates":[{"field":"TRANSFER_AMOUNT","line":42,"literalType":"numericLexeme","value":"1700000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"CURRENCY","line":43,"literalType":"string","value":"EUR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":47,"literalType":"string","value":"Oracle Masterclass","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":128,"literalType":"string","value":"General Benjii","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":98,"reason":"Symbol reference; binding and value require source review"},{"field":"amount","line":99,"reason":"Symbol reference; binding and value require source review"},{"field":"currency","line":100,"reason":"Symbol reference; binding and value require source review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
