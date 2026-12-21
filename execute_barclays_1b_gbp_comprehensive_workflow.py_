#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_barclays_1b_gbp_comprehensive_workflow.py","sha256BeforeConversion":"13be0daf194ce0a7e2a7bb98639a72664c7ba78d637b57eed149058820e9b079","candidates":[{"field":"amount","line":35,"literalType":"numericLexeme","value":"1000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":36,"literalType":"string","value":"GBP","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiaryName","line":37,"literalType":"string","value":"FOUNDATION THE ONE AND ONLY STAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceVault","line":44,"literalType":"string","value":"Investec-Marjorie-Nostro","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"reference","line":45,"literalType":"string","value":"BARCLAYS-1B-GBP-COMPREHENSIVE","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":122,"literalType":"string","value":"Barclays 1B GBP Transfer","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":120,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":121,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":146,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":148,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":149,"reason":"Indexed lookup; source record and key context required"},{"field":"valueDate","line":151,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":203,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":366,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":419,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":420,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
