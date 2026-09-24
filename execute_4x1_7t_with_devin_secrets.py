#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_4x1_7t_with_devin_secrets.py","sha256BeforeConversion":"2844e06fd28dcae5ed16cd39c07d6abf50e20752b90730aa8128c687abf4fe62","candidates":[{"field":"TRANSFER_AMOUNT","line":43,"literalType":"numericLexeme","value":"1700000000000.00","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"CURRENCY","line":44,"literalType":"string","value":"EUR","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"name","line":48,"literalType":"string","value":"Oracle Masterclass","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":110,"reason":"Symbol reference; binding and value require source review"},{"field":"currency","line":111,"reason":"Symbol reference; binding and value require source review"},{"field":"beneficiary_name","line":114,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary_account","line":115,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary_iban","line":116,"reason":"Indexed lookup; source record and key context required"},{"field":"reference","line":119,"reason":"Interpolated text; referenced values require review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
