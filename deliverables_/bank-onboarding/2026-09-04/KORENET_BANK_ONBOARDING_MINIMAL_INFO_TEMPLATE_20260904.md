# KoreNet Bank Onboarding - Minimal Information, Instructions and Authorisation

This document requests the minimum information, technical instructions, and written
authorisation required to connect KoreNet with [BANK NAME] for fund movement and
reconciliation. It does not authorise a payment, settlement, credential issuance,
credential change, credential activation of any kind, or production activation.
Completing this document is a prerequisite step only.

This document does not replace or satisfy KoreNet's full security, compliance,
sanctions-screening, KYC/AML, and data-residency onboarding requirements. Those
remain separate, mandatory prerequisites to production activation, independent of
this document.

This document is a bilateral factual confirmation and administrative authorisation to
record connectivity information only. It does not amend, vary, supersede, or take
precedence over any master banking services agreement, account agreement, terms of
business, or messaging-service agreement between the Bank and Kore Collective Pty
Ltd, all of which remain in full force and unaffected. It creates no rights
enforceable by any person other than the Bank and Kore Collective Pty Ltd. Each
signatory below represents that they hold actual authority to sign for the limited
purpose described in Section 5. This document is governed by the governing law of
any master agreement identified in Section 1; where none is identified, it is
governed by the law of South Africa and the courts of South Africa have exclusive
jurisdiction.

## Rules for the engagement

- Nominate an authorised business owner, technical onboarding owner, security contact,
  operations contact, and incident escalation contact at the Bank.
- Provide written references from the Bank's own system of record. Verbal confirmation
  is not production evidence.
- Do not send or receive passwords, API secrets, private keys, PGP private keys, token
  seeds, or complete certificates through ordinary email or chat.
- Use the Bank's approved secure credential/certificate exchange channel.
- Record document versions, issue dates, expiry dates, environment, ticket/reference
  numbers, and the name/role of the Bank approver for every item below.
- Keep sandbox/UAT and production credentials, certificates, endpoints, accounts, and
  approvals completely separate.

## 1. Legal entity and mandate

1. The exact Kore Collective legal entity and registration details enrolled by the Bank.
2. Customer/CIF number and any online banking organisation/profile identifiers.
3. Accounts in scope: currencies, account types, BIC, branch identifiers, ownership.
4. Authorised signatories, preparers, releasers, and segregation-of-duties rules for
   any file/API payment batch.
5. Services enabled per account: account information, statements, beneficiary
   validation, domestic transfer, host-to-host, bulk payment, SWIFT, and any
   cross-border service.
6. Transaction limits, daily limits, dual/multi-authorisation rules, cut-off times,
   value-date rules, holiday calendars, and sanctions/compliance holds.
7. The Bank team authorised to certify UAT and approve production promotion.
8. Confirmation that KYC/AML and sanctions-screening review of this relationship has
   been completed or is separately in progress, with the responsible team named.
9. A data-residency and permitted-processing statement covering where information
   exchanged under this document may be stored and processed.

## 2. Minimal technical information needed

Three items unblock the connection; everything else is internal to KoreNet.

1. **Transport trust.** Confirm one of the following, in writing:
   - A Bank-issued mutual-TLS certificate for KoreNet's connecting system - accepted
     certificate profile, issuing CA, complete trust chain, subject/SAN requirements,
     key algorithm/size, renewal and revocation procedure; or
   - The Bank's written approval of a trusted-topology / source-IP allowlist
     alternative to mTLS, with an explicit reference or ticket number, the Bank's
     confirmed AP/ASN, and the exact KoreNet source egress IP addresses covered by
     that approval. A self-declared network document is not sufficient; approval
     must come from the Bank. A trusted-topology approval is valid for 90 days from
     the date of Bank approval and must be reconfirmed in writing before expiry;
     KoreNet will give the Bank written notice of any change to its egress IP ranges
     with reasonable prior notice.
2. **API/host-to-host credentials.** Client ID, client secret, API key, or
   channel/application ID, as already issued, or to be issued through the Bank's own
   independent onboarding procedure - this document does not instruct or authorise
   issuance, it records the base URL, token endpoint, grant type, scopes, and token
   lifetime once issued. Once received via the Bank's secure exchange channel, any
   credential is loaded directly into KoreNet's Key Vault and is never held in
   ticketing systems, email, or plaintext files.
3. **Confirmation and statement feed.** The mechanism the Bank will use to confirm
   transaction status back to KoreNet: real-time API callback, webhook, or file-based
   statement feed (SFTP or equivalent) - including the exact schema, field mapping,
   status/reason-code catalogue, and the meaning of receipt, validation, acceptance,
   posting, rejection, return, and reversal codes.

## 3. Instructions for providing this information

1. Return Section 1 as a signed letter or portal confirmation from the Bank's system
   of record, not as a verbal or informal reply.
2. Provide the transport-trust decision (Section 2, item 1) as a written approval
   referencing a ticket, policy, or onboarding case number.
3. Issue API credentials (Section 2, item 2) only through the Bank's secure
   credential-exchange channel, never by ordinary email or chat.
4. Supply the confirmation/statement feed contract (Section 2, item 3) together with
   sample test data and, where available, an OpenAPI specification or file-format
   schema.
5. Identify sandbox/UAT environment details separately from production, with an
   explicit statement of which environment each item above belongs to.

## 4. Authorisation required before activation

1. Written confirmation from the Bank's authorised technical owner that Sections 1-3
   are complete and accurate for the intended environment.
2. Internal KoreNet sign-off recording the same information against KoreNet's node
   registry, before any credential is placed into a live configuration.
3. No production activation, live credential issuance, credential change, credential
   activation of any kind, or fund movement proceeds without a separate, explicit
   internal authorisation referencing this completed document - this document itself
   is a prerequisite record, not an activation instruction.
4. Completion of KYC/AML and sanctions-screening review (Section 1, item 8) and
   confirmation of the data-residency statement (Section 1, item 9), independent of
   the signatures in Section 5.

## 5. Authorisation signatures

Environment this authorisation applies to: ______________________ (Sandbox / UAT / Production)

By signing below, each party confirms that the information recorded in Sections 1-3
is accurate and complete for the environment named above, and authorises KoreNet to
record this connection against its internal node registry. Signature does not itself
authorise production activation, credential issuance, credential change, credential
activation of any kind, or fund movement - that remains subject to the separate
internal authorisation described in Section 4, item 3.

The KoreNet signatory below must not be the same person who completed Sections 1-3
of this document.

**On behalf of the Bank**

Name: _______________________________________________

Title: ______________________________________________

Signature: __________________________________________

Date: _______________________________________________

Reference / ticket number: __________________________

**On behalf of Kore Collective Pty Ltd (KoreNet)**

Name: _______________________________________________

Title: ______________________________________________

Signature: __________________________________________

Date: _______________________________________________

Node registry reference: ____________________________

**Compliance/Risk sign-off (Kore Collective Pty Ltd) - independent of the signatory above**

Name: _______________________________________________

Title: ______________________________________________

Signature: __________________________________________

Date: _______________________________________________

Confirmation: KYC/AML and sanctions-screening review of this relationship is
complete or separately tracked, and the data-residency statement in Section 1, item
9 has been reviewed. ____ (initial)

This document records requested information only. No payment, settlement, credential
change, or production activation is authorised by this document.
