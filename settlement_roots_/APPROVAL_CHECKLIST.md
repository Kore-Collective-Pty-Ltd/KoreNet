# KoreNet Settlement Roots — Approval Checklist (KORENET_SETTLEMENT_ROOT_HANDOFF)

**Status:** IMPLEMENTED_PENDING_BANK_VERIFICATION · Commit `8485903445` (branch `fix/omega-portal-img`)
**Production activation authorized:** NO — blocked until all items below are approved.

## Implemented (all 10 tasks, 20 non-production tests passing)

- SETTLEMENT-001 settlement-root DB schema (`settlement_roots/schema/settlement_roots.sql`)
- SETTLEMENT-002 ZAR EFT (pain.001) + RTGS (pacs.008/SAMOS) adapters
- SETTLEMENT-003 USD ACH (NACHA) + Fedwire adapters
- SETTLEMENT-004 KYC/AML/sanctions gates (injected, fail-closed)
- SETTLEMENT-005 KoreVault tokenized credentials (raw bank data rejected)
- SETTLEMENT-006 Bank evidence + two-reviewer route-verification workflow
- SETTLEMENT-007 KoreLedger reconciliation (zero-variance)
- SETTLEMENT-008 Azure Service Bus error outbox (retry + dead-letter)
- SETTLEMENT-009 Teams error-channel routing (message policy enforced)
- SETTLEMENT-010 Non-production test suite (all requiredTests pass)

## Approvals required — per route

Each rail route needs the 9 authenticated external evidence items plus
**two distinct authorized reviewers** before it can be marked VERIFIED.
Platform/dashboard status is not evidence.

### ZAR root — EFT and RTGS

- [ ] BANK_LEGAL_IDENTITY
- [ ] BANK_REGULATORY_IDENTITY
- [ ] ACCOUNT_OWNERSHIP_CONFIRMATION
- [ ] AUTHORIZED_SIGNER_CONFIRMATION
- [ ] SETTLEMENT_ACCOUNT_CONFIRMATION
- [ ] RAIL_PARTICIPATION_OR_SPONSOR_CONFIRMATION
- [ ] ROUTING_IDENTIFIER_CONFIRMATION
- [ ] BANK_CONNECTIVITY_TEST
- [ ] BANK_ACCEPTANCE_CONFIRMATION
- [ ] Reviewer 1 sign-off: ____________
- [ ] Reviewer 2 sign-off: ____________

### USD root — ACH and FEDWIRE

- [ ] Same 9 evidence items per rail
- [ ] Reviewer 1 sign-off: ____________
- [ ] Reviewer 2 sign-off: ____________

## Production gate (all required before activation)

- [ ] bank_relationship_verified
- [ ] settlement_account_verified
- [ ] rail_connectivity_verified
- [ ] compliance_signoff_received
- [ ] security_review_passed
- [ ] reconciliation_test_passed
- [ ] rollback_test_passed
- [ ] authorized_release_approval_received
