#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_4x1_7t_try_base64_sig.py","sha256BeforeConversion":"79a388230a085306330f30173d9d539db30fe4f2ea528ae9fcd8a7f5987552f0","candidates":[{"field":"TRANSFER_AMOUNT","line":41,"literalType":"numericLexeme","value":"1700000000000","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"CURRENCY","line":42,"literalType":"string","value":"EUR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":45,"literalType":"string","value":"Oracle Masterclass","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":104,"reason":"Symbol reference; binding and value require source review"},{"field":"currency","line":105,"reason":"Symbol reference; binding and value require source review"},{"field":"beneficiary_name","line":108,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary_account","line":109,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary_iban","line":110,"reason":"Indexed lookup; source record and key context required"},{"field":"reference","line":113,"reason":"Interpolated text; referenced values require review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
