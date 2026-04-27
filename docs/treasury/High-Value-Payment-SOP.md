# High-Value Payment SOP (T+0)

## Document Control
- SOP ID: TREASURY-HVP-T0-001
- Version: 1.0
- Effective Date: 2026-04-27
- Owner: Treasury Operations
- Review Cycle: Quarterly

## Purpose
Define the mandatory control workflow for same-day, high-value outgoing payments to reduce operational, fraud, and compliance risk.

## Scope
Applies to all outgoing same-day (T+0) payments at or above the internal high-value threshold.

## Required Roles
- Requestor
- Maker (initiates payment)
- Checker (independent verifier)
- Final Releaser (if required by authority matrix)
- Compliance Reviewer (for escalations)

## Pre-Execution Requirements
1. Confirm documented business purpose and source-of-funds rationale.
2. Verify beneficiary name, bank, and account ownership through approved bank verification methods.
3. Complete sanctions, AML, and PEP screening with a clear result.
4. Validate account balance and intraday liquidity.
5. Confirm same-day cutoff and settlement eligibility with the processing bank.

## Execution Procedure
1. Maker creates payment instruction in treasury platform.
2. Checker independently re-keys and verifies all payment fields.
3. Perform out-of-band callback using pre-registered contact data only.
4. Checker approves only if all controls pass with no mismatch.
5. Final Releaser approves according to delegated authority limits.
6. Submit payment and capture bank confirmation/reference.

## Mandatory Control Rules
1. No single-person initiation and release.
2. No day-of-payment beneficiary detail changes without enhanced approval.
3. Any mismatch (name, account, callback identity, amount, value date) triggers immediate hold.
4. Escalate holds to Treasury Head and Compliance before release.
5. Maintain full immutable audit trail for policy retention period.

## Post-Execution Procedure
1. Record bank confirmation, timestamp, and channel used.
2. Post reconciliation entry in ledger/ERP.
3. Attach evidence pack: request, screening, callback notes, approvals, confirmation.
4. Complete same-day exception review if any manual override occurred.

## Exception Handling
- Status must be set to HOLD on any control failure.
- Overrides require written approval from authorized signatories and Compliance.
- All exceptions must include root-cause notes and remediation owner.

## Audit Artifacts Checklist
- [ ] Payment request and business justification
- [ ] Beneficiary verification evidence
- [ ] AML/Sanctions/PEP screening result
- [ ] Callback verification record
- [ ] Maker/Checker/Releaser approvals
- [ ] Bank confirmation/reference
- [ ] Reconciliation posting ID
- [ ] Exception notes (if applicable)

## Related Templates
- Folder Index: README.md
- Approval Matrix (template): README.md
- Delegated Authority Policy (production): Delegated-Authority-Policy-Production.md
- Delegated Authority Policy (template): Delegated-Authority-Policy-Template.md
- Beneficiary Registration Form: Beneficiary-Registration-Form.md
- AML / Sanctions Screening Record: AML-Sanctions-Screening-Record.md
- Callback Verification Log: Callback-Verification-Log.md
- Approval Form: High-Value-Payment-Approval-Form.md
- Locked Form: High-Value-Payment-Approval-Form-Locked.md
- Quick Checklist: High-Value-Payment-Quick-Checklist.md
- Payment Reconciliation Confirmation: Payment-Reconciliation-Confirmation.md
- Training Example: High-Value-Payment-Training-Example.md
