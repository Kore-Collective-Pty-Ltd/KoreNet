# MetroBank CHF 500M and Standard Bank USD 1B Sovereign Operator Runbook

This runbook is for an authorized Kore operator running inside a bank-controlled
production environment. It does not grant chat, CI, or an automation agent
authority to approve or execute funds movement.

No state-changing execution was performed from this chat session. The repo
requires the runbook confirmation gate for any state-changing operation, and the
execution surface described in repo policy is not available in the current tool
list.

## Mandatory confirmation gate

Use the exact phrase below before any state-changing runbook execution:

- `CONFIRM RUNBOOK EXECUTION: RB-METROBANK-CHF500M-KIP-POSTCOMPLETE-GFO777`
- `CONFIRM RUNBOOK EXECUTION: RB-STDBANK-USD1B-CITIBANKNY-PACS008-GFO777`

If the confirmation phrase does not match exactly, stop and reject execution.

## Runbook A — MetroBank CHF 500M KIP resync, post-transfer completion, and sovereign GFO

### Scope

- Sender: Kore Collective Pty Ltd
- Source bank: Metropolitan Bank and Trust Company, Manila (`MBTCPHMMXXX`)
- Source account: `KORE-NOSTRO-MBTC-CHF-001`
- Beneficiary: First Fideliter Holdings Inc
- Beneficiary account: `FIDELITER-MBTC-CHF-001`
- Amount: `500000000 CHF`
- Settlement type: `T+0 NOSTRO INTRABANK`
- Kore ID: `KORE-TXN-09052601/C5CB9FB6-D914`
- UETR: `4109baed-8d8a-425a-a597-d16bfafadb1c`
- Transaction reference: `KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9`
- Verified bank officer: `CHESKA BUAN`
- Verified document anchors: BankBridge POP and deposit-slip payloads already exist in repo artifacts

### Verified evidence already present

- POP payload confirms `PAYMENT CONFIRMED AND APPLIED`
- Deposit slip payload confirms `DEPOSITED`
- BankBridge evidence uses the same Kore ID, UETR, transaction reference, value date, amount, and beneficiary account

### Hard fail gates

Do not continue if any gate is red:

1. `KORENET_JWT_SECRET` or `JWT_SECRET` is loaded in the production shell.
2. `LICK_HMAC_SECRET` or `KORE_LICK_HMAC_KEY` is loaded in the production shell.
3. The transaction anchors exactly match the verified values in this runbook.
4. BankBridge POP and deposit-slip evidence match the same Kore ID, UETR, and beneficiary account.
5. MetroBank branch, officer, and value date match the existing artifacts.
6. KIP API health is green and LICK authentication validates.
7. OmniFinal-MX post-transfer completion path is green.
8. `korenet_protocol.GFO_777_OPERATIONS` loads successfully from the production environment.
9. No fallback mode, local stub mode, or test credential is in use.
10. Audit sink and evidence directory are writable before execution starts.

### Step 1 — Preflight evidence lock

Confirm these files before any action:

- `.bankbridge_pop_body.txt`
- `bankbridge-pop-payload.json`
- `bankbridge_deposit_body_2.txt` or `bankbridge_deposit_body_3.txt`
- `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py`

Operator checks:

1. Verify Kore ID is `KORE-TXN-09052601/C5CB9FB6-D914` everywhere.
2. Verify UETR is `4109baed-8d8a-425a-a597-d16bfafadb1c` everywhere.
3. Verify reference is `KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9` everywhere.
4. Verify amount is `500000000 CHF` and beneficiary account is `FIDELITER-MBTC-CHF-001`.
5. Stop if any mismatch appears.

### Step 2 — Sovereign authentication preflight

Load the production shell with live credentials only:

```powershell
$env:KORENET_JWT_SECRET="<production secret>"
$env:LICK_HMAC_SECRET="<production secret>"
```

Then confirm the environment supports:

1. All LICK variants required by the MetroBank sovereign script.
2. All UV variants required by the MetroBank sovereign script.
3. Quantum handshake and OmniVision prerequisites.
4. API reachability to the production KoreNet endpoint.

### Step 3 — KIP resync

Execute the KIP resync only against the verified anchors above. The repo API surface expects the Kore ID, transaction reference, and UETR to be supplied together.

Minimum required payload:

```json
{
  "koreId": "KORE-TXN-09052601/C5CB9FB6-D914",
  "transactionRef": "KC-NOSTRO-METROBANK-CHF-2026-05-09-F523E9",
  "uetr": "4109baed-8d8a-425a-a597-d16bfafadb1c",
  "includeTraces": true,
  "includeCompliance": true,
  "includeVaultOps": true
}
```

Expected result:

1. `success: true`
2. New `resyncId`
3. Sections marked complete for transaction core, messaging evidence, vault certificates, compliance approvals, ledger notifications, traces, confirmations, and assurance anchors
4. Documentation URL returned by the API

### Step 4 — OmniFinal-MX post-transfer completion

Execute the ten-step post-transfer completion sequence tied to the same Kore ID and UETR. Treat these as atomic gates:

1. Message finality confirmation
2. Nostro ledger debit confirmation
3. Beneficiary-side local book credit confirmation
4. Settlement certificate retrieval
5. SWIFT evidence reconciliation
6. Compliance evidence bind
7. Vault operations bind
8. Ledger trace publication
9. Pay-pack manifest staging
10. Final completion acknowledgment

Do not advance past any failed step. If one step fails, stop and preserve all evidence.

### Step 5 — GFO execution policy

The MetroBank sovereign script in repo directly implements operations `1..36` from the canonical `GFO_777_OPERATIONS` list.

Execution policy:

1. Run operations `1..36` only through the MetroBank-specific sovereign workflow.
2. Record each completed operation with timestamp, elapsed time, and correlation to the Kore ID and UETR.
3. If full sovereign 777 completion is required, continue only with a second gated operator action that iterates the remaining canonical operations `37..777` from `korenet_protocol.GFO_777_OPERATIONS` in the production environment.
4. Do not mark `GFO777_COMPLETE` unless all 777 operations are executed and logged.
5. If only operations `1..36` are completed, status must remain `PARTIAL_GFO777_COMPLETION`.

### Step 6 — Suggested production execution surface

The repo-backed MetroBank workflow entrypoint is:

```powershell
python .\retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py
```

Use it only after the confirmation phrase is provided and all fail gates are green.

### Step 7 — Post-settlement verification

Verify all of the following before closing the runbook:

1. POP status remains `PAYMENT CONFIRMED AND APPLIED`.
2. Deposit slip status remains `DEPOSITED`.
3. KIP resync returns a valid resync report.
4. Post-transfer completion report is archived.
5. GFO log records every completed operation.
6. Pay Pack PDF v7.7.7 and execution summary JSON are archived.
7. Audit records include Kore ID, UETR, transaction reference, and operator identity.

### Step 8 — Required evidence bundle

Persist these artifacts:

- POP payload and rendered document
- Deposit slip payload and rendered document
- KIP resync response and documentation URL
- OmniFinal-MX completion evidence
- GFO operation log
- Pay Pack PDF v7.7.7
- Execution summary JSON
- Correlated operator approval record

## Runbook B — Standard Bank USD 1B to Citibank New York PACS.008 sovereign execution

### Scope

This section is based on the existing Standard Bank authorized-signer runbook plus repo evidence for Citibank New York beneficiary handling. The repo contains the Standard Bank operator template and several 1B Citibank flows, but it does not contain one exact, transaction-specific Standard Bank to Citibank New York USD 1B runbook with fully resolved beneficiary anchors.

Verified inputs:

- Sender bank: Standard Bank Treasury (`SBZAZAJJ` / `051001`)
- Repo-backed beneficiary identity: `Elaine D Papa Attorney at Law`
- Amount: `USD 1,000,000,000.00 ($1 billion)`
- Rail: `SWIFT_PACS008` / `pacs.008.001.08` only
- Settlement target: T+0 OmniFinal-MX
- Required approval scope: `STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0`
- Citibank New York BIC: `CITIUS33XXX`
- Citibank New York ABA: `021000089`

Repo-aligned beneficiary candidate from the 1B Citibank execution family:

- Candidate beneficiary account: `6877035346`
- Candidate beneficiary naming variants seen in repo: `Elaine D Papa Attorney at Law`, `Elaine D. Papas, Attorney at Law, Escrow Account`, `E Papas`

Unresolved fields that must come from signed SSI before execution:

- Final SSI-confirmed beneficiary legal name spelling if it differs from the repo-backed Elaine Papa or Papas variants
- Final SSI-confirmed beneficiary account number if it differs from the repo-aligned candidate `6877035346`
- Exact Kore ID
- Exact UETR
- Exact payment reference or instruction ID

### Hard fail gates

Do not continue if any gate is red:

1. Standard Bank API credentials are loaded.
2. Citibank API credentials are loaded if beneficiary-side health validation is required.
3. PACS-only policy is green and MT103 remains blocked.
4. Beneficiary legal name, account number, BIC, and ABA come from signed SSI.
5. Operator approval secret is loaded directly or via Azure Key Vault.
6. Operator approval actor, scope, expiry, and HMAC signature validate.
7. UETR is canonical lowercase UUIDv4.
8. `korenet_protocol.GFO_777_OPERATIONS` loads successfully.
9. Standard Bank and Citibank rail health are both green.
10. No test credentials or fallback rail are active.

### Step 1 — Preflight-only report

Use the existing Standard Bank operator pattern first. Do not dispatch funds during preflight.

Minimum preflight checks:

1. Confirm PACS-only route.
2. Confirm Citibank New York SSI values from signed source documents and verify whether they resolve to the repo-aligned account `6877035346`.
3. Confirm account supports `USD 1,000,000,000.00 ($1 billion)` outbound dispatch.
4. Confirm Standard Bank OAuth health.
5. Confirm Citibank beneficiary rail health.

### Step 2 — Resolve transaction anchors before execution

Before any payment dispatch, freeze these values in the production shell or signed operator worksheet:

```text
BENEFICIARY_NAME=<signed SSI value; repo-backed default is Elaine D Papa Attorney at Law>
BENEFICIARY_ACCOUNT=<signed SSI value; repo-aligned candidate is 6877035346>
BENEFICIARY_BIC=CITIUS33XXX
BENEFICIARY_ABA=021000089
KORE_ID=<generated for this payment>
UETR=<canonical lowercase uuidv4>
PAYMENT_REFERENCE=<bank-approved reference>
APPROVAL_SCOPE=STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0
```

Stop if any of these are missing.

### Step 3 — Authorized approval generation

Only the authorized signer may create the approval payload. Validate:

1. Amount is exactly `USD 1,000,000,000.00 ($1 billion)`.
2. Message type is `pacs.008.001.08`.
3. Beneficiary BIC is `CITIUS33XXX`.
4. Beneficiary ABA is `021000089`.
5. Actor and approval scope match the production authorization and the scope is `STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0` unless explicitly superseded by signed bank approval artifacts.

### Step 4 — Production execution

Execute only after preflight is green, SSI is resolved, and approval exports are loaded.

Execution policy:

1. Dispatch via Standard Bank PACS.008 only.
2. Reject any path that downgrades to MT103.
3. Require bank ACK with payment identifiers.
4. Bind Kore ID, UETR, payment reference, and SSI-confirmed beneficiary account into all evidence.
5. Stop immediately on any auth, rail, or beneficiary mismatch.

### Step 4a — Repo-backed execution surface

The Standard Bank execution family already exists in repo at:

```powershell
python .\Scripts\standard_bank\preflight_standard_bank_pacs008_1b_elaine_papa.py --fail-on-red
python .\Scripts\standard_bank\approve_standard_bank_pacs008_1b_elaine_papa.py --actor bryan@korenet.cloud --approval-scope STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0 --valid-for-minutes 15
python .\Scripts\standard_bank\execute_standard_bank_pacs008_1b_elaine_papa.py
```

Do not execute the approval or dispatch commands until the confirmation phrase has been recorded and the SSI-confirmed beneficiary values are loaded into the required environment variables.

### Step 5 — KIP resync and post-transfer completion

After confirmed dispatch, run KIP resync and post-transfer completion on the exact Standard Bank payment anchors created in Step 2.

Minimum required outputs:

1. KIP resync report with traces and compliance enabled.
2. Post-transfer completion report with settlement confirmation.
3. Beneficiary-side acknowledgment through the PACS response chain.

### Step 6 — GFO sovereign execution

Unlike the MetroBank script, this runbook requires full sovereign completion if the operator chooses the GFO777 path.

Execution rule:

1. Iterate the full canonical `GFO_777_OPERATIONS` list.
2. Record all `777` operations in the execution log.
3. Do not compress, skip, or summarize missing operations.
4. If execution stops early, mark the payment `PARTIAL_GFO777_COMPLETION` and escalate for operator review.

### Step 7 — Payment document retrieval

After settlement confirmation, retrieve:

- Proof of payment
- Transfer slip
- Deposit slip or beneficiary confirmation
- PACS acknowledgment chain
- Settlement confirmation
- Pay Pack PDF v7.7.7
- Execution summary JSON

### Step 8 — Required evidence bundle

Persist these artifacts:

- Preflight report
- Signed SSI instruction set
- Authorized approval payload with signature protected out of band
- Execution report JSON
- Kore ID, UETR, and payment reference
- KIP resync report
- Post-transfer completion report
- Full GFO 777 log
- Payment documents and pay pack manifest

## Operator close-out

Do not mark either runbook complete until:

1. The exact confirmation phrase has been recorded.
2. All fail gates were green at execution time.
3. All evidence artifacts are archived.
4. Final status is one of `SETTLED`, `PARTIAL_GFO777_COMPLETION`, or `FAILED_CLOSED`.
5. Any unresolved Standard Bank to Citibank New York field has been replaced with signed SSI data before dispatch.