# Single-Script Offline Conversion Pilot

The owner subsequently approved extending this pattern to the remaining financial scripts. See the [completed batch conversion and verification](OFFLINE_CONVERSION_BATCH.md). The pilot below remains unchanged; its [generated draft](BOFA_OFFLINE_PROPOSAL_PILOT.json) is retained for comparison.

## Scope

The original pilot converted only [the BofA journal script](../../execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py). Its historical filename remains for discoverability; it no longer executes a journal entry.

- Retains the existing proposed account mapping, holders, USD 100000.00 amount, purpose and requested rail. These are configured proposals, not verified bank facts.
- Uses an exact decimal string for the amount. No arithmetic or rounding occurs.
- Masks accounts in stdout and saved drafts. Full original mapping remains in the source; this pilot is not a source-data redaction project.
- Does not fetch credentials, sign requests, contact services, generate transaction identifiers or submit payments.
- Does not create files at import time. Default invocation prints a redacted draft only.
- Optional `--output` writes a new draft file and refuses to overwrite existing evidence or create missing directories.
- Reports local-only audit delivery honestly. No EventBus or Teams notification is sent.
- Exit zero means draft generation succeeded, never payment success. There is no execution switch.

## Run Locally

```powershell
python execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py
python execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py --output path/to/new-proposal.json
```

The legacy submission, signing-header, execution-summary and journal-slip functions were removed deliberately. `build_payload()` retains proposed inputs but leaves transaction IDs unissued; it is not an authorized dispatch payload. Callers relying on the former execution behavior must migrate separately, not interpret this draft as a posting acknowledgement.

## Verification and Review

[Seven offline tests](../../tests/test_offline_bofa_journal_proposal.py) passed: import safety, offline imports, deterministic draft construction, preserved amount/redaction, credential-independent stdout, exclusive file creation, rejected execution flags and missing-directory handling. The generated draft was also checked independently for redaction and false execution/signature/verification flags.

This pilot does not approve the account mapping, IOLTA designation, available funds, settlement timing or transaction. Subsequent approval selected offline conversion for the remaining financial scripts, not financial execution. Candidate roles and required evidence still need human review.