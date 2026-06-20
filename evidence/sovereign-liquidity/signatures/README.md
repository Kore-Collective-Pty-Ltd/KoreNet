# Signatures - Sovereign Liquidity Governance

**Status:** Pending human sign-off  
**SPENDABLE:** false  

## Party sign-off forms (print, sign, and file here)

| Role | Markdown | PDF | Checkpoints owned |
| --- | --- | --- | --- |
| Commander | [COMMANDER_SIGN_OFF.md](COMMANDER_SIGN_OFF.md) | [COMMANDER_SIGN_OFF.pdf](COMMANDER_SIGN_OFF.pdf) | A1, A2, A6, A8, B6, B8, C6, C7, D1, D7, E1, E4, E5, E7 |
| Operator | [OPERATOR_SIGN_OFF.md](OPERATOR_SIGN_OFF.md) | [OPERATOR_SIGN_OFF.pdf](OPERATOR_SIGN_OFF.pdf) | A4, A7, A8, B1-B3, B7, D3-D6, E2, E3 |
| Treasurer | [TREASURER_SIGN_OFF.md](TREASURER_SIGN_OFF.md) | [TREASURER_SIGN_OFF.pdf](TREASURER_SIGN_OFF.pdf) | A3, A5, B4, B5, C1-C5, D2, E6, E7 |

Regenerate PDFs: `python docs/treasury/sovereign-liquidity/scripts/generate_signoff_pdfs.py`

Reconstruct phase quorum + multisig roster scaffold: `python docs/treasury/sovereign-liquidity/scripts/reconstruct_quorum.py`

## Quorum artifacts

| File | Purpose |
| --- | --- |
| [phase-quorum-v1.json](phase-quorum-v1.json) | Phase minimum quorums (A–E) and joint checkpoints (A8, E7) |
| [multisig-roster-v1.json](multisig-roster-v1.json) | 2-of-3 roster slots (populate after key ceremony) |


| Phase | Index |
| --- | --- |
| A - Pre-deployment | [phase-a/PHASE_A_SIGN_OFF_INDEX.md](phase-a/PHASE_A_SIGN_OFF_INDEX.md) |
| B - Contract authorisation | [phase-b/PHASE_B_SIGN_OFF_INDEX.md](phase-b/PHASE_B_SIGN_OFF_INDEX.md) |
| C - Liquidity authorisation | [phase-c/PHASE_C_SIGN_OFF_INDEX.md](phase-c/PHASE_C_SIGN_OFF_INDEX.md) |
| D - Bridge activation | [phase-d/PHASE_D_SIGN_OFF_INDEX.md](phase-d/PHASE_D_SIGN_OFF_INDEX.md) |
| E - Go-live | [phase-e/PHASE_E_SIGN_OFF_INDEX.md](phase-e/PHASE_E_SIGN_OFF_INDEX.md) |

## JSON approval records

Each checkpoint has a template JSON in the corresponding `phase-*` folder. Replace `status: PENDING` with `APPROVED` only after signature on the role form (PDF or markdown).

**Do not** store PII, private keys, or API secrets in JSON records.
