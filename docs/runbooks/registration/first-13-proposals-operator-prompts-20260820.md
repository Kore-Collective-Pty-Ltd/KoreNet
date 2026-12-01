# First 13 Proposals - Operator Prompts (2026-08-20)

Use these prompts in your runbook execution channel. Any state-changing execution still requires the external gate: PNR preflight pass, kill-switch clear, and a valid signed approval envelope.

*(All operator prompts below are `mandatory: AGENTS.md confirmation gate — the typed
phrase + signed envelope + PNR are the gate itself; role: authorized operator; resume
automation: never. Item 12's "human-selected goodDigest" is `mandatory: artifact
selection bound into the signed approval — the signer, not the handler, chooses the
convergence target; role: signing operator`.)*

## 1) RB-KRN-CONT-MIGRATION-001.step9.import
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-CONT-MIGRATION-001

Operator instruction prompt:
Execute runbook RB-KRN-CONT-MIGRATION-001 using proposal config/migration/rb-krn-cont-migration-001.step9-import.proposal.yaml in fail-closed mode. Abort unless all listed preconditions are true.

## 2) RB-KRN-CONT-MIGRATION-001.executor.deploy
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-EXECUTOR-DEPLOY-001

Operator instruction prompt:
Execute runbook RB-KRN-EXECUTOR-DEPLOY-001 using proposal config/migration/rb-krn-cont-migration-001.executor-deploy.proposal.yaml with rolling health gate and digest pinning. Abort if image digest is not pinned.

## 3) KOREID-VAULT-PROVISIONING-001 (proposal only)
Registration prompt:
Prepare runbook registrations required to operationalize config/vaults/koreid-vault-provisioning.proposal.yaml (mint, create, fund) without executing any money movement.

Operator instruction prompt:
Do not execute this artifact directly. Convert proposal into registered runbooks, then execute those runbooks separately with their own confirmation phrases.

## 4) RB-DOCS-SHAREPOINT-MIGRATION-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-DOCS-SHAREPOINT-MIGRATION-001

Operator instruction prompt:
Execute dry-run first for RB-DOCS-SHAREPOINT-MIGRATION-001 and promote to execute only after upload verification gates pass.

## 5) RB-VAULT-OWNERSHIP-BACKFILL-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-VAULT-OWNERSHIP-BACKFILL-001

Operator instruction prompt:
Execute RB-VAULT-OWNERSHIP-BACKFILL-001 in dry-run first, then apply only ownership/custody fields in allowedMutation.

## 6) TREASURY-FUNDING-EXECUTOR-CONTRACT-001 (contract only)
Registration prompt:
Register a human-owned treasury funding executor implementation for contract config/runbooks/treasury-funding-executor.contract.yaml.

Operator instruction prompt:
Do not execute this contract artifact. Implement and register external executor operations, then run funding via that executor under Tier-2 gate.

## 7) RB-CARD-NONACTIVE-ARCHIVE-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-CARD-NONACTIVE-ARCHIVE-001

Operator instruction prompt:
Run RB-CARD-NONACTIVE-ARCHIVE-001 as dry-run only until executable=true and disabledForExecution=false are approved and deployed.

## 8) RB-CARD-SYNC-EVIDENCE-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-CARD-SYNC-EVIDENCE-001

Operator instruction prompt:
Run RB-CARD-SYNC-EVIDENCE-001 only after binding reviewed sync handler and enabling execution; otherwise reject fail-closed.

## 9) RB-CRONJOB-SUSPEND-DUPLICATE-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-CRONJOB-SUSPEND-DUPLICATE-001

Operator instruction prompt:
Execute RB-CRONJOB-SUSPEND-DUPLICATE-001 only for namespace korenetprod and only for duplicate cronjobs with default/korenet counterparts.

## 10) RB-KRN-CONT-MIGRATION-001 (runbook declaration)
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-CONT-MIGRATION-001

Operator instruction prompt:
Keep phase 4 blocked unless ratification and authoritative source records are confirmed. No financial mutation allowed.

## 11) RB-KRN-DOMAIN-MIGRATION-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-DOMAIN-MIGRATION-001

Operator instruction prompt:
Execute read-only phases only. Reject per-lane import unless all lane preconditions are satisfied.

## 12) RB-KRN-SPLIT-BRAIN-CONVERGE-001
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-SPLIT-BRAIN-CONVERGE-001

Operator instruction prompt:
Execute only after human-selected goodDigest is supplied per target and runbook is enabled in executor.

## 13) RB-KRN-VAULT-FUND-001 execution checklist
Execution prompt:
CONFIRM RUNBOOK EXECUTION: RB-KRN-VAULT-FUND-001

Operator instruction prompt:
Treat config/runbooks/rb-krn-vault-fund-001.execution-checklist.yaml as checklist only. Execute RB-KRN-VAULT-FUND-001 only after all gates G1-G6 are true.

## Global rejection prompt (recommended)
If any gate fails:
REJECT EXECUTION: Gate failure detected (approval envelope/PNR/kill-switch/registration/executable state). No state change performed.
