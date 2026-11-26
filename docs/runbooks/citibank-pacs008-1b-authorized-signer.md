# Citibank PACS.008 USD 1B Authorized Signer Runbook

This runbook is for an authorized Kore operator running inside a bank-controlled
production environment. It does not grant chat, CI, or an automation agent
authority to approve or execute funds movement.

## Scope

- Sender: Kore Collective Pty Ltd Citibank nostro `233832985000`
- Beneficiary: Elaine D Papa Attorney at Law SSI supplied out of band
- Amount: `1000000000.00 USD`
- Rail: `SWIFT_PACS008` / `pacs.008.001.08` only
- Settlement target: T+0
- Required approval scope: `CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0`
- Required operator actor: `bryan@korenet.cloud`

## Hard fail gates

Do not continue if any gate is red:

1. Citibank CitiConnect production credentials are loaded.
2. Azure PostgreSQL persistence is active; no SQLite/local fallback is allowed.
3. UETR is canonical lowercase UUIDv4, 36 characters with hyphens.
4. UETR/UV/rail/ledger sync gates are green.
5. Beneficiary account, BIC, and ABA come from signed SSI instructions.
6. `CITIBANK_OPERATOR_APPROVAL_SECRET` is loaded directly or via Azure Key Vault.
7. Operator approval actor, scope, expiry, and HMAC signature are present.
8. Citibank connector health reports PACS-only and MT103 blocked.

## Preflight-only health report

Run this first. It never calls CitiConnect payment initiation and never dispatches
funds:

```bash
source .venv/bin/activate
export CITIBANK_OPERATOR_APPROVAL_SCOPE=CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0
python Scripts/citibank/preflight_citibank_pacs008_1b_elaine_papa.py --fail-on-red
```

The report is written under `artifacts/citibank_pacs008/` and contains
`dispatch_attempted=false`. Treat a red preflight as a hard stop.

## Generate approval exports

Only the authorized signer may run this step:

```bash
source .venv/bin/activate
export CITIBANK_OPERATOR_APPROVAL_SECRET_NAME=CITIBANK-OPERATOR-APPROVAL-SECRET
export CITIBANK_OPERATOR_APPROVAL_SCOPE=CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0
python Scripts/citibank/approve_citibank_pacs008_1b_elaine_papa.py \
  --actor bryan@korenet.cloud \
  --approval-scope CITIBANK_PACS008_USD_1B_ELAINE_PAPA_T0 \
  --valid-for-minutes 15
```

Review the printed immutable approval payload. *(mandatory: eyes-on approval —
the signer's payload review IS the approval act; role: authorized signer
`bryan@korenet.cloud`; resume automation: never.)* If it matches the intended
payment, export the printed variables in the same production shell. Do not send
the approval secret or approval signature through chat.

## Execute in production

Execute only after the green preflight and authorized approval exports are in the
same shell:

```bash
python Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py
```

The executor fails closed unless the approval scope is exact, the approval has
not expired, the UETR is lowercase UUIDv4, PACS-only policy holds, Citibank auth
succeeds, and the bank API returns a PACS.008 ACK with bank identifiers.

## Audit evidence

Persist these artifacts:

- Preflight report JSON
- Approval payload line, with signature redacted outside the signer shell
- Execution report JSON
- Citibank API payment ID/reference
- Searchable UETR value
- LICK audit anchor hashes/signatures

Never mark the payment credited, posted, available, or spendable until the
relevant rails and ledger layers confirm settlement visibility.
