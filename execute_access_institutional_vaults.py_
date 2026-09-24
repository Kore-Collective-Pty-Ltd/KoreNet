#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_access_institutional_vaults.py","sha256BeforeConversion":"09e5ebccb162bb833e0e0f7b6f2241c127b4b154e7a5f56bbcf799a013309832","candidates":[{"field":"name","line":60,"literalType":"string","value":"Kore Society Sovereign DAO Cooperative","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":73,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":88,"literalType":"string","value":"ZAR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":224,"literalType":"string","value":"KoreNet Superadmin","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":636,"literalType":"string","value":"CustomTitle","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":646,"literalType":"string","value":"CustomHeading","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":656,"literalType":"string","value":"CustomBody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":806,"literalType":"string","value":"CustomTitle","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":816,"literalType":"string","value":"CustomHeading","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":826,"literalType":"string","value":"CustomBody","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"amount","line":1167,"literalType":"numericLexeme","value":"0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":1168,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"currency","line":388,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":430,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":443,"reason":"Indexed lookup; source record and key context required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
