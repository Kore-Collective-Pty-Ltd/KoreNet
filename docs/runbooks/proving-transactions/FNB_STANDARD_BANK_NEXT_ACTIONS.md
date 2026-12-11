---
title: FNB and Standard Bank Next Actions for ZAR 1.00 Proving Transaction
status: ACTIONS_REQUIRED
classification: CUSTOMER_BANK_HANDOVER
proposalId: FNB-BW-MAIDEN-ZAR1-PROVING-20260806
lastReviewedUtc: 2026-08-06T00:00:00Z
---

# FNB and Standard Bank Next Actions

**DRAFT / UNSIGNED / NON-EXECUTABLE / NOT BANK-ISSUED**

This checklist states exactly what the account holder and bank relationship
teams must complete before the proposed ZAR 1.00 proving transaction can move
forward. Do not place full account numbers, passwords, client secrets, API keys,
certificates, tokens, one-time PINs, or approval signatures in chat, email, issue
comments, or source control.

## What This Test Requires

For the two requested source-bank tests to an FNB beneficiary:

- Standard Bank and RMB are separate **sending banks**. Each must validate its
      own debit account and submission channel.
- FNB is the **beneficiary bank** and must validate the receiving account and
  later provide credit evidence.
- Direct FNB API credentials are **not required merely to receive** this test.
  They are required only if KoreNet is expected to call an FNB API directly.
- The current proposal is blocked and non-executable. No matching payment
  runbook or confirmation phrase exists.
- Each source has a separate ZAR 1.00 proposal, payment reference, review, bank
      receipt, and reconciliation result. There is no automatic fallback.

## Actions for BW Maiden

Complete these items through authenticated bank channels:

- [ ] Obtain current FNB proof of account ownership for the controlled account
      ending `6273`. It must show the account holder, bank, account status,
      account type, and issue date.
- [ ] Confirm the account can receive a domestic ZAR credit and is not dormant,
      frozen, restricted, or closed.
- [ ] Verify the full FNB account number directly in the FNB app, branch, or
      authenticated bank document. Do not send the full number in chat.
- [ ] Identify the Standard Bank debit account in the Standard Bank controlled
      channel and confirm you are authorized to use it.
- [ ] Identify the RMB debit account in the RMB controlled channel and confirm
      you are authorized to use it.
- [ ] Confirm cleared funds cover ZAR 1.00 and any bank fee.
- [ ] Choose two unique, non-sensitive payment references and record them in the
      controlled operator worksheet, one per source bank.
- [ ] Nominate the Treasury reviewer and Compliance reviewer who will check the
      beneficiary, source, amount, purpose, and duplicate-payment result.

Provide back only non-secret evidence references, for example document date,
masked suffix, bank case number, and reviewer names. Do not provide credential
values or unmasked account details.

## Request to FNB

*(All bank-channel requests below are `mandatory: external bank confirmation —
only the bank can assert account state/fields/fees; role: operator via the
authenticated relationship channel; resume automation: only when a bank API
exposes these confirmations.)*

Ask the FNB relationship manager or authenticated support channel to confirm:

1. The controlled account ending `6273` is open and can receive domestic ZAR.
2. The account-holder name expected on incoming payment validation.
3. Whether the account type or product has any low-value credit restriction.
4. What bank-originated evidence will be available after credit: authenticated
   transaction detail, statement line, credit advice, or bank reference.
5. The bank case/reference number for this verification request.

FNB must not be asked to confirm a transaction that has not been submitted.

## Request to Standard Bank for the ZAR 1.00 Test

For a human bank-channel proving transaction, ask Standard Bank to confirm:

1. The debit account is enabled for a domestic ZAR payment to FNB.
2. The required beneficiary fields and clearing method for a ZAR 1.00 payment.
3. The expected fee, cutoff behavior, value date, and payment-status evidence.
4. The source-bank reference and receipt format produced after submission.
5. The authenticated process for querying or recalling an ambiguous payment.

No payment should be submitted until the FNB and Standard Bank verification
items above are complete and the two human reviewers have signed the operator
handover. *(mandatory: dual-control signoff — two reviewers, not one; role:
authorized reviewers; resume automation: never.)*

## Request to RMB for the ZAR 1.00 Test

Ask RMB through an authenticated relationship-management or banking channel to
confirm:

1. The controlled RMB treasury account is open and enabled for a domestic ZAR
      payment to the FNB beneficiary.
2. The required beneficiary fields and clearing method.
3. The expected fee, cutoff behavior, value date, and payment-status evidence.
4. The bank reference and receipt format produced after submission.
5. Whether routing through the FirstRand BIC `FIRNZAJJ` is correct for this RMB
      product and source account.

The repository's `RMB_ZAR_CORRIDOR` reference and `FIRNZAJJ` route are internal
configuration only. They do not prove account ownership, balance, debit
authority, or current bank routing.

## Additional Standard Bank H2H Onboarding

Complete this section only if KoreNet automation through Standard Bank H2H is
required. The OAuth/API credential set is present in the controlled vault, but
the following transport and endpoint facts still require bank confirmation:

- [ ] Correct production HTTPS H2H API base URL.
- [ ] Correct OAuth token URL.
- [ ] `pain.001` submission path and required version/content type.
- [ ] `pain.002` or equivalent status-query/callback path.
- [ ] Scope and validity confirmation for the issued client ID, client secret,
      and API key. Values remain in Key Vault and are never copied into this
      document.
- [ ] One bank-approved transport method:
  - Standard Bank-issued mTLS client certificate and chain; or
  - Standard Bank trusted-topology approval with a bank-issued reference and
    allowlisting of the real Azure egress addresses.
- [ ] Written confirmation of the outbound allowlist and inbound callback
      configuration.

Current measured Azure egress addresses to provide to Standard Bank for
allowlist review are:

```text
48.216.145.180
48.216.137.226
13.92.69.153
135.237.67.215
4.156.232.176
128.203.68.11
```

The inbound KoreNet address for bank callbacks is `172.191.98.135`. Standard
Bank must confirm the exact callback hostname and path before activation.

Do not provide the self-generated KoreNet AP/ASN document as bank-network proof.
Its claimed network is not owned or announced by KoreNet. Use the measured Azure
addresses above and a reference issued by Standard Bank.

## Optional Direct FNB API Onboarding

Skip this section for a normal Standard Bank-to-FNB beneficiary credit. Complete
it only if direct FNB API access is a separate requirement:

- [ ] FNB issues a real client ID and client secret through its secure channel.
- [ ] FNB confirms OAuth URL, API base URL, payment/status paths, scopes, and
      supported payment product.
- [ ] FNB confirms mTLS or trusted-topology requirements and the applicable IP
      allowlist.
- [ ] FNB supplies a bank case/reference for onboarding and test certification.

The currently stored FNB client ID and secret are placeholder-equivalent and
cannot authenticate a direct FNB call. Never replace them by sending values in
chat; use the governed credential-capture channel.

## Evidence to Return to the KoreNet Team

Return only this non-secret completion summary:

| Item | Required evidence reference | Status |
|---|---|---|
| FNB ownership/status verified | Masked document reference and issue date |  |
| FNB receiving eligibility | FNB case/reference |  |
| Standard debit authority | Masked account reference and reviewer |  |
| Standard payment method/fee | Bank case/reference |  |
| RMB debit authority | Masked account reference and reviewer |  |
| RMB payment method/fee | Bank case/reference |  |
| Standard payment reference reserved | Masked/non-sensitive reference |  |
| RMB payment reference reserved | Masked/non-sensitive reference |  |
| Treasury review | Reviewer and timestamp |  |
| Compliance review | Reviewer and timestamp |  |
| H2H endpoint confirmation, if used | Standard Bank case/reference |  |
| H2H transport admission, if used | Bank-issued topology/certificate reference |  |
| Direct FNB API onboarding, if used | FNB onboarding case/reference |  |

## Ready-to-Proceed Rule

Each human-channel test is ready for operator consideration only when its FNB,
source-bank, reference, Treasury, and Compliance evidence rows are complete.
H2H rows are additionally required for KoreNet-to-Standard Bank automation.
Direct FNB API onboarding is not required for receipt at FNB.

Even when the checklist is complete, this document does not authorize or submit
a payment. At preparation time, no payment was submitted and no funds moved.