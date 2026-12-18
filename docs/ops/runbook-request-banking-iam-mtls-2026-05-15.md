# Runbook Request Package: Banking IAM + mTLS Superadmin

Date: 2026-05-15
Requested by: Bryan
Scope: banking.korenet.cloud
Purpose: Add all employees as users and issue/install a superadmin mTLS certificate for bryan@korenet.cloud.

## Why this package exists
The live runbook registry currently does not include IAM onboarding or mTLS certificate issuance/install runbooks for banking.korenet.cloud. This package defines two runbooks for review and registration.

## Proposed Runbook 1

### Metadata
- Proposed ID: RB-BANKING-USERS-BULK-ONBOARD-001
- Name: Banking Users Bulk Onboard
- Risk: HIGH
- Confirmation required: true
- Confirmation phrase:
  - CONFIRM RUNBOOK EXECUTION: RB-BANKING-USERS-BULK-ONBOARD-001

### Objective
Provision all active employees as users of banking.korenet.cloud with least-privilege default roles.

### Inputs
- correlationId (required)
- operatorId (required)
- sourceDirectory (required): Entra group, HRIS export, or approved employee source
- targetApp (required): banking.korenet.cloud
- roleMappingPolicy (required): default role map by department/job grade
- dryRun (optional, default=true)
- includeContractors (optional, default=false)

### Preconditions
- Source identity dataset is signed/approved and current (<= 24h old)
- Duplicates and suspended/terminated users excluded
- Role mapping policy approved by security/compliance *(mandatory: privilege
  policy signoff — bulk identity grants may not self-approve; role:
  security/compliance approver; resume automation: never)*
- Break-glass accounts excluded from bulk overwrite

### Execution Outline
1. Validate source dataset schema and signature.
2. Compute delta: add/update/skip/deactivate candidates.
3. Validate role assignments against policy and deny over-privileged grants.
4. Apply onboarding changes in idempotent batches.
5. Verify login eligibility and role grants for each created/updated user.
6. Emit structured audit artifact and summary.

### Guardrails
- No privilege escalation beyond approved mapping.
- No account deletion in this runbook.
- Fail closed on policy mismatch.
- All errors must produce structured logs and eventbus publication.

### Outputs
- usersAdded
- usersUpdated
- usersSkipped
- usersFailed
- artifactPath (CSV/JSON evidence)
- timestampUtc
- correlationId

### Rollback Strategy
- Disable only users added in current correlationId batch.
- Revert changed roles to prior snapshot for updated users.

### Acceptance Criteria
- 100% eligible active employees onboarded or flagged with explicit reasons.
- Zero unauthorized role assignments.
- Full audit trail linked to correlationId.

## Proposed Runbook 2

### Metadata
- Proposed ID: RB-BANKING-MTLS-SUPERADMIN-CERT-001
- Name: Banking mTLS Superadmin Certificate Issue and Install
- Risk: CRITICAL
- Confirmation required: true
- Confirmation phrase:
  - CONFIRM RUNBOOK EXECUTION: RB-BANKING-MTLS-SUPERADMIN-CERT-001

### Objective
Issue, bind, and install an mTLS superadmin certificate for bryan@korenet.cloud for banking.korenet.cloud access.

### Inputs
- correlationId (required)
- operatorId (required)
- principalUpn (required): bryan@korenet.cloud
- targetApp (required): banking.korenet.cloud
- certProfile (required): superadmin-mtls
- validityDays (required): policy-bounded
- keyAlgorithm (required): ECDSA P-256 or RSA-3072 per policy
- installTargets (required): workstation/device identifiers
- rotateExisting (optional, default=false)
- dryRun (optional, default=true)

### Preconditions
- Principal identity is active and verified.
- Superadmin elevation approved (ticket + approver evidence).
- CA/Key Vault policy allows profile issuance.
- Device trust posture compliant for install targets.

### Execution Outline
1. Validate approvals, policy, and principal status.
2. Generate keypair in approved boundary (HSM/TPM when required).
3. Issue certificate from approved CA profile.
4. Bind certificate fingerprint to principal and app access policy.
5. Install cert chain and client cert on approved targets.
6. Validate mTLS handshake and superadmin authorization path.
7. Publish structured audit evidence including thumbprint and expiry.

### Guardrails
- Private key must never be exported in plaintext.
- Enforce EKU/KU constraints for client authentication only.
- Reject install on non-compliant or unapproved devices.
- Fail closed if validation checks fail.

### Outputs
- certificateThumbprint
- serialNumber
- notBeforeUtc
- notAfterUtc
- installStatusByTarget
- validationStatus
- artifactPath (evidence bundle)
- correlationId

### Rollback Strategy
- Revoke newly issued cert if post-issuance validation fails.
- Remove certificate bindings from app policy.
- Purge installed cert from targets if required by policy.

### Acceptance Criteria
- bryan@korenet.cloud can complete mTLS auth to banking.korenet.cloud.
- Superadmin access works only with valid mTLS cert.
- Revocation test succeeds and denies access after revoke.
- Full audit trail linked to correlationId.

## Required Platform Team Actions
1. Review/approve both runbook definitions.
2. Register both IDs in the runbook registry used by runbooks_listRunbooks.
3. Deploy runbook implementations to the approved executor.
4. Confirm IDs visible in list API.

## Verification Command (post-registration)
Use the runbook listing endpoint/tool and confirm both IDs are present:
- RB-BANKING-USERS-BULK-ONBOARD-001
- RB-BANKING-MTLS-SUPERADMIN-CERT-001

## Operator Confirmation Strings (exact)
*(mandatory: AGENTS.md confirmation gate — bulk identity writes and superadmin
cert issuance; role: authorized operator; resume automation: never.)*
- CONFIRM RUNBOOK EXECUTION: RB-BANKING-USERS-BULK-ONBOARD-001
- CONFIRM RUNBOOK EXECUTION: RB-BANKING-MTLS-SUPERADMIN-CERT-001
