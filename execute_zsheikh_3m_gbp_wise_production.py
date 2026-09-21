#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_zsheikh_3m_gbp_wise_production.py","sha256BeforeConversion":"2893caf607483f4f94bd2bf1597c2cdad8c8942757654a3ef02518c29468ab8d","candidates":[{"field":"amount","line":72,"literalType":"numericLexeme","value":"3000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":73,"literalType":"string","value":"GBP","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":76,"literalType":"string","value":"ZAHEER SHEIKH","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":88,"literalType":"string","value":"Capitec Bank - KoreNet Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":75,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"source_vault","line":87,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"amount","line":103,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":104,"reason":"Object attribute; runtime object value required"},{"field":"beneficiary","line":105,"reason":"Object attribute; runtime object value required"},{"field":"source_vault","line":106,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":171,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":172,"reason":"Object attribute; runtime object value required"},{"field":"source_vault","line":173,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":240,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":241,"reason":"Object attribute; runtime object value required"},{"field":"name","line":297,"reason":"Symbol reference; binding and value require source review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
