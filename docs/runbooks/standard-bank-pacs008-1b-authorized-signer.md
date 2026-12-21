# Standard Bank PACS.008 USD 1B Authorized Signer Runbook

This runbook is for an authorized Kore operator running inside a bank-controlled
production environment. It does not grant chat, CI, or an automation agent
authority to approve or execute funds movement.

## Scope

- Sender: Kore Collective Pty Ltd — Standard Bank Treasury (SBZAZAJJ / 051001)
- Beneficiary: Elaine D Papa Attorney at Law — SSI supplied out of band
- Amount: `1,000,000,000.00 USD`
- Rail: `SWIFT_PACS008` / `pacs.008.001.08` only — **no MT103 anywhere**
- Settlement target: T+0 OmniFinal-MX via SAMOS RTGS
- Required approval scope: `STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0`
- Required operator actor: `bryan@korenet.cloud`
- GFO protocol: 36-step (all must complete)

## Hard fail gates

Do not continue if any gate is red:

1. Standard Bank API credentials are loaded (`STANDARD_BANK_CLIENT_ID`, `STANDARD_BANK_CLIENT_SECRET`, `STANDARD_BANK_API_KEY`).
2. Azure PostgreSQL persistence is active; no SQLite/local fallback is allowed.
3. UETR is canonical lowercase UUIDv4, 36 characters with hyphens, version nibble `4`.
4. UETR/UV/rail/ledger sync gates are green.
5. Beneficiary account, BIC, and ABA come from signed SSI instructions (`ELAINE_D_PAPA_ATTORNEY_ACCOUNT`, `ELAINE_D_PAPA_ATTORNEY_BIC`, `ELAINE_D_PAPA_ATTORNEY_ABA`).
6. `STDBANK_OPERATOR_APPROVAL_SECRET` is loaded directly or via Azure Key Vault (`STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME`).
7. Operator approval actor, scope, expiry, and HMAC-SHA256 signature are present and valid.
8. Standard Bank connector health reports PACS-only and MT103 blocked.
9. LICK key is present (`UNIVERSAL_LICK_HMAC_KEY` or `KORE_LICK_HMAC_KEY` or `LICK_HMAC_SECRET`).
10. GFO 36-step list loaded and validated (exactly 36 entries).
11. Citibank PACS-only rail health gate is green (`CITIBANK_CLIENT_ID`, `CITIBANK_CLIENT_SECRET`, `CITIBANK_API_KEY`) with no dispatch attempted.

## Important: currency note

Standard Bank Treasury account may be ZAR-denominated. Verify with bank whether
the treasury operational account supports USD 1B outbound SWIFT or whether a
forex/conversion step is required before dispatch. The script accepts USD in
constants but the authorized signer must confirm account capability.
*(mandatory: external bank confirmation — only Standard Bank can assert account
currency capability at this band; role: authorized signer; resume automation:
only if the bank API exposes account capability — check connector health
endpoint first, it does not currently report this.)*

## Step 1 — Preflight-only health report

Run this first. It never calls Standard Bank payment initiation and never
dispatches funds:

```bash
source .venv/bin/activate
export STDBANK_OPERATOR_APPROVAL_SCOPE=STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0
python Scripts/standard_bank/preflight_standard_bank_pacs008_1b_elaine_papa.py --fail-on-red
```

The report is written under `artifacts/standard_bank_pacs008/` and contains
`dispatch_attempted: false`. Treat a red preflight as a hard stop.

## Step 2 — Ensure Key Vault secret exists

If this is the first execution, create the operator approval secret in Azure Key
Vault:

```bash
export STDBANK_OPERATOR_APPROVAL_KEYVAULT_NAME=koreconfigsa
python Scripts/standard_bank/approve_standard_bank_pacs008_1b_elaine_papa.py \
  --ensure-keyvault-secret
```

## Step 3 — Generate approval exports

Only the authorized signer may run this step:

```bash
export STDBANK_OPERATOR_APPROVAL_SECRET_NAME=STDBANK-OPERATOR-APPROVAL-SECRET
python Scripts/standard_bank/approve_standard_bank_pacs008_1b_elaine_papa.py \
  --actor bryan@korenet.cloud \
  --approval-scope STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0 \
  --valid-for-minutes 15
```

Review the printed immutable approval payload. *(mandatory: eyes-on approval —
the signer's review of the payload against intended payment IS the approval act;
role: authorized signer `bryan@korenet.cloud`; resume automation: never — an
automated check would make the agent its own approver.)* Verify:
- Kore ID and UETR match the preflight report
- Amount is exactly `1000000000.00 USD`
- Beneficiary account matches SSI
- Scope is `STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0`
- Actor is `bryan@korenet.cloud`
- Message type is `pacs.008.001.08`

If the payload matches the intended payment, export the printed variables in the
same production shell. Do not send the approval secret or approval signature
through chat.

## Step 4 — Execute in production

Execute only after the green preflight and authorized approval exports are in the
same shell:

```bash
python Scripts/standard_bank/execute_standard_bank_pacs008_1b_elaine_papa.py
```

The executor fails closed unless:
- The approval scope is exact (`STDBANK_PACS008_USD_1B_ELAINE_PAPA_T0`)
- The approval has not expired
- The UETR is canonical lowercase UUIDv4
- PACS-only policy holds (MT103 blocked)
- Standard Bank OAuth2 auth succeeds
- The bank API returns a PACS.008 ACK with bank identifiers
- All 36 GFO steps are loaded

## Step 5 — Retrieve payment documents

After confirmed settlement, retrieve all bank-issued documents:

```bash
python Scripts/standard_bank/retrieve_standard_bank_1b_payment_documents.py
```

This retrieves from Standard Bank API:
- Proof of Payment (POP) — sender branded
- Transfer Slip — sender branded
- Deposit Slip — beneficiary bank branded
- Bank Slip / Confirmation — sender branded
- SWIFT ACK (pacs.002) — network
- Bank Reply / Confirmation — sender branded
- Settlement Confirmation — T+0 finality
- Pay Pack PDF 7.7.7 — consolidated manifest

All documents are written to `artifacts/standard_bank_pacs008/documents/`.

## Step 6 — Post-settlement verification

After execution report shows `DISPATCHED` or `SETTLED`:

1. Confirm the UETR is searchable and traceable on SWIFT gpi.
2. Verify LICK audit anchor hashes in the execution report.
3. Confirm beneficiary bank ACK via pacs.002 status.
4. Verify APO pipeline states: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.
5. Do not mark SPENDABLE until beneficiary bank confirms credit.

## Step 7 — Audit evidence

Persist these artifacts:

- Preflight report JSON (`dispatch_attempted: false`)
- Approval payload line, with signature redacted outside the signer shell
- Execution report JSON (with LICK audit anchor)
- Standard Bank API payment ID/reference
- Searchable UETR value (canonical lowercase UUIDv4)
- LICK audit anchor hashes/signatures (8 LICK variants)
- UV acknowledgments (8 UV variants)
- All payment documents from Step 5
- Pay Pack PDF 7.7.7 manifest

Never mark the payment credited, posted, available, or spendable until the
relevant rails and ledger layers confirm settlement visibility through the APO
pipeline.
