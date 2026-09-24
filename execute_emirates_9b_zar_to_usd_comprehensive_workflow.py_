#!/usr/bin/env python3
"""Offline proposal adapter; historical filename, no execution capability."""

import json
from offline_financial_proposal import build_proposal as _build_proposal, run_cli

DEFINITION = json.loads('{"source":"execute_emirates_9b_zar_to_usd_comprehensive_workflow.py","sha256BeforeConversion":"12c21f33b31967226570910025c89409f48b60fe066a7b0231b9daa685298981","candidates":[{"field":"currency","line":48,"literalType":"string","value":"USD","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"beneficiaryName","line":50,"literalType":"string","value":"KHADIJA ISLAM PERFUME TRADING L.L.C","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"purpose","line":59,"literalType":"string","value":"9B ZAR to USD T+0 Flash Settlement","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"reference","line":60,"literalType":"string","value":"EMIRATES-9B-ZAR-USD-T0","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceAccount","line":61,"literalType":"string","value":"63172234460","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"sourceVault","line":63,"literalType":"string","value":"FNB-ZAR-Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"},{"field":"destinationVault","line":64,"literalType":"string","value":"Emirates-USD-Vault","role":"UNCLASSIFIED_SOURCE_CANDIDATE"}],"unresolvedFields":[{"field":"amount","line":47,"reason":"Object attribute; runtime object value required"},{"field":"amount","line":153,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":154,"reason":"Indexed lookup; source record and key context required"},{"field":"beneficiary","line":156,"reason":"Indexed lookup; source record and key context required"},{"field":"sourceAccount","line":240,"reason":"Indexed lookup; source record and key context required"},{"field":"sourceVault","line":253,"reason":"Indexed lookup; source record and key context required"},{"field":"destinationVault","line":254,"reason":"Indexed lookup; source record and key context required"},{"field":"transferAmount","line":279,"reason":"Indexed lookup; source record and key context required"},{"field":"currency","line":364,"reason":"Indexed lookup; source record and key context required"},{"field":"amount","line":392,"reason":"Function call; not executed; verified result or reviewed input required"},{"field":"currency","line":393,"reason":"Function call; not executed; verified result or reviewed input required"}]}')

def build_proposal(*, correlation_id: str, timestamp_utc: str):
    return _build_proposal(DEFINITION, correlation_id=correlation_id, timestamp_utc=timestamp_utc)

def main(argv=None):
    return run_cli(DEFINITION, argv)

if __name__ == "__main__":
    raise SystemExit(main())
