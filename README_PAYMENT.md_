Payment instruction tools (LOCAL, DO NOT SEND)
===============================================

What this is
------------
- A small, local-only Python utility to generate a payment instruction (ISO20022 pain.001 XML) and a JSON instruction file.
- It validates IBAN and SWIFT format and writes output files to a local folder for review.

Important safety note
---------------------
This code does NOT and cannot send real money. Do not treat generated files as authorisations. Use them only as templates or for internal testing and review. Actual payments must be executed through your bank's secured channels, with required approvals and compliance checks.

Files added
-----------
- `tools/generate_payment.py` - CLI and functions to validate and generate an XML/JSON payment instruction.
- `tests/test_generate_payment.py` - unit tests for the generator (happy path + file creation).

Quick usage (example)
---------------------
Run locally (PowerShell):

py -3 tools\generate_payment.py \
  --amount 1000000000 \
  --currency GBP \
  --iban CH6108735628900000402 \
  --account-name "FOUNDATION THE ONE AND ONLY STAR" \
  --bic BARCCHGG \
  --beneficiary-address "Barclays Bank (Suisse) S.A., Chemin de Grange-Canal 18-20, P.O. Box 3941, 1211 Geneva 3, Switzerland" \
  --reference "Payment for settlement" \
  --outdir out

This will write an example pain.001 XML and a JSON instruction into the `out/` folder.

Compliance checklist (manual)
----------------------------
1. Confirm payer account and available balance.
2. Obtain sign-off from authorised signatories.
3. Run AML/sanctions screening for beneficiary and parties.
4. Record approvals, audit trail and reconciliation references.
5. Submit to bank via their secure channel (SWIFT, bank portal, or API) — do not use these files unless explicitly accepted by the bank.
