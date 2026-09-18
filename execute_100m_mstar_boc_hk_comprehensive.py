#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_100m_mstar_boc_hk_comprehensive.py","sha256BeforeConversion":"5a957f2d570d64c79985953bef373379882ad205c12695ba4b31c26a80e4e429","candidates":[{"field":"amount","line":58,"literalType":"numericLexeme","value":"100000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":59,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":64,"literalType":"string","value":"MSTAR BOC HK Institutional Account","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":106,"literalType":"string","value":"CustomTitle","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":118,"literalType":"string","value":"CustomHeading","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":130,"literalType":"string","value":"CustomBody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":63,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"amount","line":1857,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1858,"reason":"Object attribute; runtime object value required"},{"field":"beneficiary","line":1860,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1977,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":1978,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
