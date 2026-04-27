# High-Value Payment Approval Form (Locked Template)

Use this version for production operations. Do not release payment if any required field is empty or marked as failed.

## Completion Rules
1. All fields tagged [REQUIRED] must be completed.
2. Any failed screening or callback result requires status HOLD and escalation.
3. No maker may also act as checker or releaser.
4. Date/time fields must include timezone.
5. Approval band and approver titles must match active delegated authority policy.

## Transaction Details
- [REQUIRED] Payment ID:
- [REQUIRED] Request Date/Time:
- [REQUIRED] Intended Value Date: T+0 / T+1
- [REQUIRED] Currency:
- [REQUIRED] Amount:
- [REQUIRED] Debit Account Name:
- [REQUIRED] Debit Account Number:

## Beneficiary Details
- [REQUIRED] Beneficiary Full Name:
- [REQUIRED] Beneficiary Bank:
- [REQUIRED] Beneficiary Account Number:
- [OPTIONAL] Beneficiary Branch/SWIFT:
- [REQUIRED] Payment Reference/Narrative:

## Business and Risk Validation
- [REQUIRED] Business Purpose:
- [REQUIRED] Source of Funds Confirmed: Yes / No
- [REQUIRED] Beneficiary Ownership Verified: Yes / No
- [REQUIRED] AML Screening Result: Pass / Fail
- [REQUIRED] Sanctions Screening Result: Pass / Fail
- [REQUIRED] PEP Screening Result: Pass / Fail
- [REQUIRED] Risk Rating: Low / Medium / High

## Callback Verification (Out-of-Band)
- [REQUIRED] Verified By:
- [REQUIRED] Verified Contact Used (pre-registered only):
- [REQUIRED] Verification Date/Time:
- [REQUIRED] Callback Outcome: Pass / Fail
- [OPTIONAL] Notes:

## Control Confirmation
- [REQUIRED] Maker Re-key Complete: Yes / No
- [REQUIRED] Checker Independent Match Complete: Yes / No
- [REQUIRED] Cutoff Validated for Intended Value Date: Yes / No
- [REQUIRED] Any Beneficiary Changes Today: Yes / No
- [REQUIRED if previous = Yes] Enhanced Approval Attached: Yes / No
- [REQUIRED] Delegated Authority Policy ID/Version:
- [REQUIRED] Authority Band Applied (for amount):

## Approval Matrix
- [REQUIRED] Maker Name:
- [REQUIRED] Maker Job Title:
- [REQUIRED] Maker Signature:
- [REQUIRED] Maker Date/Time:

- [REQUIRED] Checker Name:
- [REQUIRED] Checker Job Title:
- [REQUIRED] Checker Signature:
- [REQUIRED] Checker Date/Time:

- [REQUIRED] Final Releaser Name:
- [REQUIRED] Final Releaser Job Title:
- [REQUIRED] Final Releaser Signature:
- [REQUIRED] Final Releaser Date/Time:

## Submission and Reconciliation
- [REQUIRED] Bank Submission Date/Time:
- [REQUIRED] Bank Confirmation/Reference Number:
- [REQUIRED] Settlement Status: Pending / Settled / Rejected
- [REQUIRED] Reconciliation Entry ID:
- [REQUIRED] Reconciliation Date/Time:

## Exception and Escalation Log
- [REQUIRED] Exception Triggered: Yes / No
- [REQUIRED if previous = Yes] Exception Description:
- [REQUIRED if previous = Yes] Escalated To:
- [REQUIRED if previous = Yes] Escalation Date/Time:
- [REQUIRED if previous = Yes] Approved Override: Yes / No
- [REQUIRED if previous = Yes] Remediation Owner:
- [REQUIRED if previous = Yes] Closure Date:

## Final Compliance Attestation
I confirm that all required controls were completed and evidenced before release.

- [REQUIRED] Compliance Reviewer Name:
- [REQUIRED] Compliance Signature:
- [REQUIRED] Date/Time:
