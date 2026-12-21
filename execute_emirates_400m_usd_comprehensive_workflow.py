#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_emirates_400m_usd_comprehensive_workflow.py","sha256BeforeConversion":"d08bb8a8e868a894f00447ee61b201cf27440134adee9f14148c953ea172f66f","candidates":[{"field":"amount","line":35,"literalType":"numericLexeme","value":"400000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":36,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiaryName","line":47,"literalType":"string","value":"KHADIJA ISLAM PERFUME TRADING L.L.C","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":54,"literalType":"string","value":"USD T+0 Flash Settlement - 400M","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceVault","line":58,"literalType":"string","value":"Emirates-USD-Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":45,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":46,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":131,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":132,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":133,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":235,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":236,"reason":"Indexed lookup; source record and key context required"},{"field":"transferAmount","line":257,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":336,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":362,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":363,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
