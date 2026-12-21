#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_fnb_bw_maiden_0_zar_initialization.py","sha256BeforeConversion":"0c51f60979e4dd3e0559d054e634fe8d520ba099ab7a0722bc7de85a7a18bea4","candidates":[{"field":"amount","line":72,"literalType":"numericLexeme","value":"0.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":73,"literalType":"string","value":"ZAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"source_account","line":75,"literalType":"string","value":"1560706447","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":77,"literalType":"string","value":"BW MAIDEN","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":208,"literalType":"string","value":"KoreHeader","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":220,"literalType":"string","value":"KoreSubHeader","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":231,"literalType":"string","value":"KoreNormal","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"beneficiary","line":76,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"amount","line":90,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":91,"reason":"Object attribute; runtime object value required"},{"field":"source_account","line":92,"reason":"Object attribute; runtime object value required"},{"field":"beneficiary","line":93,"reason":"Object attribute; runtime object value required"},{"field":"source_account","line":259,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1040,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1041,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1071,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1072,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1092,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1093,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1121,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1122,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":1140,"reason":"Object attribute; runtime object value required"},{"field":"currency","line":1141,"reason":"Object attribute; runtime object value required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
