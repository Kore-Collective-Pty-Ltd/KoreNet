# ISIN Registration Proof

Generated: 2026-04-24T12:15:40.207Z
Registry: C:\Code\KoreNet\KoreNet\registries\isin_registry.json

## Summary
- Updated registry records: 208
- Total issued NCD/BOND/TREASURY_BILL records: 146
- By type: TREASURY_BILL=6, NCD=140
- Searchable identifiers present: isin=146, cusip=13, bloomberg=6, euroclear=6, clearstream=141, oin=0
- Additional data evidence present: bloomberg_registered=6, euroclear_ref=6, clearstream_ref=6, listing=141, searchable=6
- Records still missing provider search identifiers after backfill: 140

## Why Search Was Not Working
- The central registry had provider references stored in additional_data but not indexed in searchable_identifiers.
- Historical records therefore had ISIN and sometimes CUSIP, but usually no Bloomberg, Euroclear, Clearstream, or OIN key available for local search.
- This backfill promoted the existing provider metadata into searchable_identifiers wherever evidence already existed. Records still unresolved do not have enough local provider evidence and need provider confirmation.

## Recent Examples
- US2860209004 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US2860209004 | Euroclear=ECL-US2860209004 | Clearstream=CST-US2860209004
- US3336190828 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US3336190828 | Euroclear=ECL-US3336190828 | Clearstream=CST-US3336190828
- US3919833794 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US3919833794 | Euroclear=ECL-US3919833794 | Clearstream=CST-US3919833794
- US3368738759 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US3368738759 | Euroclear=ECL-US3368738759 | Clearstream=CST-US3368738759
- US5682049979 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US5682049979 | Euroclear=ECL-US5682049979 | Clearstream=CST-US5682049979
- US949746WF07 | TREASURY_BILL | Kore Collective Pty Ltd | Bloomberg=US949746WF07 | Euroclear=ECL-US949746WF07 | Clearstream=CST-US949746WF07
- ZA3192950013 | NCD | Kore Artificial Intelligence Corporation | Bloomberg=MISSING | Euroclear=MISSING | Clearstream=CLEARSTREAM-KOREAI-NCD-1BUSD-5Y-20260319-BC521600
- ZA5791831437 | NCD | KoreLynx Financial Services Ltd | Bloomberg=MISSING | Euroclear=MISSING | Clearstream=CLEARSTREAM-KORELYNX-NCD-1BUSD-5Y-20260319-75E0370C
- ZA1641961623 | NCD | Kore Conx Solutions Pty Ltd | Bloomberg=MISSING | Euroclear=MISSING | Clearstream=CLEARSTREAM-KORECONX-NCD-1BUSD-5Y-20260319-16F3D99F
- ZA3202367422 | NCD | KoreChain Technology Corporation | Bloomberg=MISSING | Euroclear=MISSING | Clearstream=CLEARSTREAM-KORECHAIN-NCD-1BUSD-5Y-20260319-6C18698B

## Output Files
- Proof JSON: isin_registration_proof_20260424T121540Z.json
- Escalation CSV: isin_provider_escalation_20260424T121540Z.csv
- Escalation JSON: isin_provider_escalation_20260424T121540Z.json
