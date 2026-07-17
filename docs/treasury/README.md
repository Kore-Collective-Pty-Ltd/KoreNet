# Treasury Documentation Index

This folder contains controlled templates for high-value payment processing and the sovereign multi-chain liquidity governance pack.

---

## Sovereign Multi-Chain Liquidity (Vaults VII–X)

**Start here for BTC/ETH/stable pools, KBTC, bridge, and Kraken/Bybit integration governance.**

| Order | Document | Use when |
| --- | --- | --- |
| 1 | [SYSTEM_OVERVIEW.md](sovereign-liquidity/SYSTEM_OVERVIEW.md) | Understanding M0–M4 layers, vaults, pools, and bridge topology |
| 2 | [APPROVAL_PLAYBOOK.md](sovereign-liquidity/APPROVAL_PLAYBOOK.md) | Phases A–E sign-off, multisig rules, SPENDABLE conditions |
| 3 | [DELEGATED_AUTHORITY_ALIGNMENT.md](sovereign-liquidity/DELEGATED_AUTHORITY_ALIGNMENT.md) | ZAR bands aligned to [DA-HVP-001-PROD](Delegated-Authority-Policy-Production.md) |
| 4 | [AUDIT_EVIDENCE_PACK.md](sovereign-liquidity/AUDIT_EVIDENCE_PACK.md) | Required evidence artifacts and `/evidence` structure |
| 5 | [EXCHANGE_INTEGRATION_PLAN.md](sovereign-liquidity/EXCHANGE_INTEGRATION_PLAN.md) | Kraken / Bybit routing, mirrors, withdrawal controls |
| 6 | [TREASURY_DASHBOARD_SPEC.md](sovereign-liquidity/TREASURY_DASHBOARD_SPEC.md) | VISIBLE → AVAILABLE → SPENDABLE monitoring views |
| 7 | [RUNBOOK.md](sovereign-liquidity/RUNBOOK.md) | Read-only preflight (`sovereign-liquidity-preflight-v1`) |
| 8 | [PREFLIGHT_REPORT.md](sovereign-liquidity/PREFLIGHT_REPORT.md) | Latest automated preflight outcome (if run) |

**Sign-off forms (PDF):** `evidence/sovereign-liquidity/signatures/` — [COMMANDER_SIGN_OFF.pdf](../../evidence/sovereign-liquidity/signatures/COMMANDER_SIGN_OFF.pdf), [OPERATOR_SIGN_OFF.pdf](../../evidence/sovereign-liquidity/signatures/OPERATOR_SIGN_OFF.pdf), [TREASURER_SIGN_OFF.pdf](../../evidence/sovereign-liquidity/signatures/TREASURER_SIGN_OFF.pdf) (markdown equivalents in same folder)

**Evidence scaffold (templates only):** `evidence/sovereign-liquidity/` at repository root.

**Related whitepapers:** [KoreTreasury](../whitepapers/koretreasury.md), [KoreBridge](../whitepapers/korebridge.md), [ExchangeLiquidity](../whitepapers/exchangeliquidity.md)

**Control note:** The liquidity pack is non-executable. Pool seed, bridge arm, and go-live require APPROVAL_PLAYBOOK phases and `CONFIRM RUNBOOK EXECUTION: <runbookId>` for any state-changing operational runbook.

---

## High-Value Payment Templates

## Start Here
**Before a payment (onboarding):**
1. Register beneficiary: [Beneficiary-Registration-Form.md](Beneficiary-Registration-Form.md) — required before any payment to a new payee

**For each payment:**
2. Read the SOP: [High-Value-Payment-SOP.md](High-Value-Payment-SOP.md)
3. Confirm authority limits: [Delegated-Authority-Policy-Production.md](Delegated-Authority-Policy-Production.md)
4. Use the locked form for live transactions: [High-Value-Payment-Approval-Form-Locked.md](High-Value-Payment-Approval-Form-Locked.md)
5. Complete AML/sanctions screening: [AML-Sanctions-Screening-Record.md](AML-Sanctions-Screening-Record.md)
6. Complete callback verification: [Callback-Verification-Log.md](Callback-Verification-Log.md)
7. Use the quick checklist during approval: [High-Value-Payment-Quick-Checklist.md](High-Value-Payment-Quick-Checklist.md)

**After release:**
8. Complete reconciliation: [Payment-Reconciliation-Confirmation.md](Payment-Reconciliation-Confirmation.md)

**Onboarding only:**
9. Training example: [High-Value-Payment-Training-Example.md](High-Value-Payment-Training-Example.md)

## Template Guide
- High-Value-Payment-SOP.md
  - Use when: You need the full process, controls, and escalation rules.
  - Primary user: Treasury operations leads, compliance reviewers.

- Delegated-Authority-Policy-Production.md
  - Use when: Looking up live authority bands, role titles, and SOD rules for real transactions.
  - Primary user: Maker, checker, releaser, compliance reviewer.

- Delegated-Authority-Policy-Template.md
  - Use when: Creating a customised policy variant for a new entity or jurisdiction.
  - Primary user: Treasury head, governance owner, compliance lead.

- AML-Sanctions-Screening-Record.md
  - Use when: Performing and recording AML, sanctions, and PEP screening on any high-value payment.
  - Primary user: Treasury Payments Officer (Maker), Checker.

- Callback-Verification-Log.md
  - Use when: Performing beneficiary callback verification before release.
  - Primary user: Treasury Payments Officer (Maker) or Checker.

- High-Value-Payment-Approval-Form-Locked.md
  - Use when: Processing real production payments.
  - Primary user: Maker, checker, releaser, compliance reviewer.

- High-Value-Payment-Approval-Form.md
  - Use when: Drafting or adapting the baseline form.
  - Primary user: Process owners and documentation maintainers.

- High-Value-Payment-Quick-Checklist.md
  - Use when: Final release decision is being made.
  - Primary user: Checker and final releaser.

- Beneficiary-Registration-Form.md
  - Use when: Adding or amending a payee in the master file before any payment.
  - Primary user: Maker (submission), Checker (verification), Releaser (approval).

- Payment-Reconciliation-Confirmation.md
  - Use when: Confirming settlement and closing out the payment control record.
  - Primary user: Treasury Payments Officer, Checker.

- High-Value-Payment-Training-Example.md
  - Use when: Running training, tabletop drills, or onboarding.
  - Primary user: New treasury and compliance staff.

## Role-Based Workflow
- Maker
  - Register new beneficiary using Beneficiary-Registration-Form.md before first payment.
  - Complete payment entry and initial validation on locked form.
  - Attach AML screening record and callback log as evidence.
  - Complete reconciliation record after settlement.

- Checker
  - Independently re-key and verify all core fields.
  - Verify beneficiary is in the approved master file.
  - Execute callback validation and complete quick checklist.
  - Review reconciliation record after settlement.

- Final Releaser
  - Confirm authority limits, controls, and checklist outcome.
  - Approve release or set HOLD and escalate.

- Compliance Reviewer
  - Review escalations, overrides, and evidence completeness.
  - Sign final compliance attestation where required.

## Control Notes
- No single-person initiation and release.
- Any failed validation requires HOLD and escalation.
- Keep all artifacts with payment reference and reconciliation ID.

## Approval Matrix (Template)
Use this as a baseline and align exact bands to your internal delegated authority policy.

| Amount Band (ZAR) | Minimum Signatories | Required Roles | Additional Conditions |
| --- | --- | --- | --- |
| Up to 1,000,000 | 2 | Maker + Checker | Standard screening and callback required |
| 1,000,001 to 10,000,000 | 3 | Maker + Checker + Final Releaser | Releaser must have delegated authority for band |
| 10,000,001 to 50,000,000 | 3 | Maker + Checker + Final Releaser | Treasury Head notification required |
| Above 50,000,000 | 4 | Maker + Checker + Final Releaser + Compliance Reviewer | Mandatory pre-release compliance sign-off |

### Escalation Triggers (Any Amount)
- Screening result not equal to Pass
- Beneficiary details changed on payment day
- Callback failed or not completed on pre-registered contact
- Reconciliation blocker or unresolved fraud alert

If any trigger is present, set HOLD and escalate before release.
