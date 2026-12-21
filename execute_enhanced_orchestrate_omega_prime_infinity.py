#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_enhanced_orchestrate_omega_prime_infinity.py","sha256BeforeConversion":"26504a38fdb7a981fdfc17902e18702d41381a04e116667e2146500cd7e00e12","candidates":[{"field":"SETTLEMENT","line":72,"literalType":"string","value":"settlement","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":390,"literalType":"string","value":"","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"name","line":434,"reason":"Symbol reference; binding and value require source review"},{"field":"description","line":528,"reason":"Symbol reference; binding and value require source review"},{"field":"description","line":622,"reason":"Symbol reference; binding and value require source review"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
