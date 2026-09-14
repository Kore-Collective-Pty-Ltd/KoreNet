#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_barclays_1b_gbp_redirect_foundation_star.py","sha256BeforeConversion":"6d5f0404ef4c8f83b0447dab8b88cfe3df9ec010780c0f6a8e6872773f6461c3","candidates":[{"field":"amount","line":63,"literalType":"numericLexeme","value":"1000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":64,"literalType":"string","value":"GBP","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":67,"literalType":"string","value":"DANMAUR COMMERCIAL LAW LIMITED","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":76,"literalType":"string","value":"FOUNDATION THE ONE AND ONLY STAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":124,"literalType":"string","value":"CustomTitle","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":136,"literalType":"string","value":"CustomHeading","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":148,"literalType":"string","value":"CustomBody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":91,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":92,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":2264,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":2265,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
