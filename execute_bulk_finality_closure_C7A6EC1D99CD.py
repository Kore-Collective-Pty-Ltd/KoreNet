#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_bulk_finality_closure_C7A6EC1D99CD.py","sha256BeforeConversion":"4e34216d8b9b6c38db0c272716147f772efe25bfe386b59169a242bdbe6f5463","candidates":[{"field":"amount","line":106,"literalType":"numericLexeme","value":"0.0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":107,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"currency","line":501,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":947,"literalType":"string","value":"APO status is not POSTED_FINAL","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":953,"literalType":"string","value":"Ops case cannot be closed due to pending items","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":959,"literalType":"string","value":"Failed to propagate availability through the path","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":965,"literalType":"string","value":"Transaction blocked by compliance (AML_HOLD, SANCTIONS_FLAG, BANK_COMPLIANCE_FREEZE)","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":971,"literalType":"string","value":"Transaction requires release before finalization","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"description","line":977,"literalType":"string","value":"General processing error during finalization","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"rail","line":105,"reason":"Null, boolean or unsupported literal; not a financial scalar"},{"field":"rail","line":116,"reason":"Null, boolean or unsupported literal; not a financial scalar"},{"field":"rail","line":159,"reason":"Null, boolean or unsupported literal; not a financial scalar"},{"field":"rail","line":348,"reason":"Object attribute; runtime object value required"},{"field":"rail","line":377,"reason":"Object attribute; runtime object value required"},{"field":"rail","line":499,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":500,"reason":"Computed expression; operands and calculation require review"},{"field":"rail","line":539,"reason":"Object attribute; runtime object value required"},{"field":"rail","line":559,"reason":"Object attribute; runtime object value required"},{"field":"rail","line":592,"reason":"Object attribute; runtime object value required"},{"field":"rail","line":770,"reason":"Object attribute; runtime object value required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
