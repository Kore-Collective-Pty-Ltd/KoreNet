#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_bofa_rollback_settlement_220b.py","sha256BeforeConversion":"feecda107e4150d6f703d200409a0f5a9ef0c49b514148b74f697ed3ae1dd219","candidates":[{"field":"beneficiary","line":31,"literalType":"string","value":"Spartan Global Inc","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":129,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":264,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiary","line":313,"literalType":"string","value":"Spartan Global Inc","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":373,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":128,"reason":"Indexed lookup; source record and key context required"},{"field":"source_account","line":130,"reason":"Incomplete or unsupported source syntax; inspect original source"},{"field":"destination_account","line":139,"reason":"Indexed lookup; source record and key context required"},{"field":"reference","line":140,"reason":"Interpolated text; referenced values require review"},{"field":"amount","line":263,"reason":"Indexed lookup; source record and key context required"},{"field":"description","line":300,"reason":"Interpolated text; referenced values require review"},{"field":"description","line":306,"reason":"Interpolated text; referenced values require review"},{"field":"amount","line":314,"reason":"Interpolated text; referenced values require review"},{"field":"amount","line":372,"reason":"Indexed lookup; source record and key context required"},{"field":"settlement","line":543,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
