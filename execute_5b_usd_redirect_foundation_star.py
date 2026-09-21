#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_5b_usd_redirect_foundation_star.py","sha256BeforeConversion":"b7186b6ee94bf7805de592fa88d133d8fe81fde1570e9f87fb51ec1449b14add","candidates":[{"field":"amount","line":61,"literalType":"numericLexeme","value":"5000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":62,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":65,"literalType":"string","value":"BARCLAYS SUISSE","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":72,"literalType":"string","value":"FOUNDATION THE ONE AND ONLY STAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":120,"literalType":"string","value":"CustomTitle","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":132,"literalType":"string","value":"CustomHeading","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":144,"literalType":"string","value":"CustomBody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":87,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":88,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":2260,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":2261,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
