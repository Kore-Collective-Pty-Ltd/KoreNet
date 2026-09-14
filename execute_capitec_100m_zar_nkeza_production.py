#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_capitec_100m_zar_nkeza_production.py","sha256BeforeConversion":"59c76443d2dfe8cf87f2044f98cd3b3dbfb6fbfaf2524f69159c72480909fd4a","candidates":[{"field":"amount","line":53,"literalType":"numericLexeme","value":"100000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":54,"literalType":"string","value":"ZAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":57,"literalType":"string","value":"Nkeza trading and projects pty ltd","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":66,"literalType":"string","value":"Capitec Bank - KoreNet Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":56,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"source_vault","line":65,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"amount","line":125,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":126,"reason":"Object attribute; runtime object value required"},{"field":"source_vault","line":127,"reason":"Indexed lookup; source record and key context required"},{"field":"destination_account","line":130,"reason":"Indexed lookup; source record and key context required"},{"field":"source_vault","line":207,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":434,"reason":"Interpolated text; referenced values require review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
