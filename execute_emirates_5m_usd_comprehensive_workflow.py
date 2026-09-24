#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_emirates_5m_usd_comprehensive_workflow.py","sha256BeforeConversion":"b63fb281bc92dad94e00437e86be9aae5ba2bae8b7e71a5a2ce329c19a41f608","candidates":[{"field":"amount","line":40,"literalType":"numericLexeme","value":"5000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":41,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiaryName","line":42,"literalType":"string","value":"KHADIJA ISLAM PERFUME TRADING L.L.C","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":51,"literalType":"string","value":"USD T+0 Flash Settlement Test","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"reference","line":52,"literalType":"string","value":"EMIRATES-FLASH-T0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceVault","line":53,"literalType":"string","value":"Emirates-USD-Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":139,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":140,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":141,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":233,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":234,"reason":"Indexed lookup; source record and key context required"},{"field":"transferAmount","line":255,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":334,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":360,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":361,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
