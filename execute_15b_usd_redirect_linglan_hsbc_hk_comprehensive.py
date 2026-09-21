#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_15b_usd_redirect_linglan_hsbc_hk_comprehensive.py","sha256BeforeConversion":"fc73ea06d793d38a90b911017d97b26e51261aad6811422850a0f5561a4830a4","candidates":[{"field":"amount","line":64,"literalType":"numericLexeme","value":"15000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":65,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":76,"literalType":"string","value":"LINGLAN GROUP LIMITED","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":815,"literalType":"string","value":"BW Maiden Governor","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":823,"literalType":"string","value":"General Benjii","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":831,"literalType":"string","value":"Kore Society Sovereign DAO Cooperative","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":839,"literalType":"string","value":"Notary Public","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"description","line":157,"reason":"Symbol reference; binding and value require source review"},{"field":"amount","line":173,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":174,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"description","line":207,"reason":"Symbol reference; binding and value require source review"},{"field":"amount","line":1759,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1760,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1799,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1800,"reason":"Object attribute; runtime object value required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
