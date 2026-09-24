#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_emirates_10m_usd_comprehensive_workflow.py","sha256BeforeConversion":"7dd22f517f53d45281cbc7983f56c00c6b09b43067e6ddd0f2bd7f70f671d368","candidates":[{"field":"amount","line":35,"literalType":"numericLexeme","value":"10000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":36,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiaryName","line":37,"literalType":"string","value":"KHADIJA ISLAM PERFUME TRADING L.L.C","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceVault","line":43,"literalType":"string","value":"Emirates-USD-Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"reference","line":44,"literalType":"string","value":"EMIRATES-10M-USD-COMPREHENSIVE","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":178,"literalType":"string","value":"Emirates 10M USD Transfer","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":176,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":177,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":202,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":204,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":205,"reason":"Indexed lookup; source record and key context required"},{"field":"valueDate","line":207,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":259,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":283,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":284,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
