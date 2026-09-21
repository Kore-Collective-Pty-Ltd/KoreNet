#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_jpm_treasury_rebalance_ledger_sync.py","sha256BeforeConversion":"1dc6544a3a77bb3554a61ad02dfed07d50feef7b0055b3a368981fc08f5da93b","candidates":[{"field":"currency","line":68,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":78,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":105,"literalType":"string","value":"Kore Society Sovereign DAO Cooperative","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":110,"literalType":"string","value":"General Benjii","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":115,"literalType":"string","value":"Notary Public","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":257,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":296,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":321,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":516,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":522,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":295,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"amount","line":320,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"amount","line":638,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":639,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
