#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_2b_escrow_real_production.py","sha256BeforeConversion":"fab7fc6162386e52351b1afa57a37661874acb45f8fbbfe0f18d4bb9d0990adf","candidates":[{"field":"amount","line":24,"literalType":"numericLexeme","value":"2000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":25,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":26,"literalType":"string","value":"Escrow settlement \\u2014 client funds deposit, visible & spendable on posting","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"value_date","line":27,"literalType":"string","value":"T+0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":35,"literalType":"string","value":"Bob Beringer","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":41,"literalType":"string","value":"KoreNet INF-01-SOV Vault Custody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"settlement_policy","line":47,"literalType":"string","value":"T+0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":28,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"amount","line":102,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":103,"reason":"Indexed lookup; source record and key context required"},{"field":"purpose","line":104,"reason":"Indexed lookup; source record and key context required"},{"field":"value_date","line":105,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"settlement_policy","line":106,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":109,"reason":"Indexed lookup; source record and key context required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
