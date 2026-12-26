"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.evaluateChangeFreeze = evaluateChangeFreeze;
const PHASE_ZERO_ALLOWED_RUNBOOKS = new Set([
    'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612',
    'RB-GOLIVE-REMEDIATION-VALIDATE-001',
    'RB-ONE-KORE-BLUEPRINT-VALIDATE-20260614',
    // Verification-only: validates durable proposal and instruction completeness.
    // It cannot call payment, settlement, ledger, or bank execution APIs.
    'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
    // Verification-only Standard Bank H2H instruction validator. It validates
    // rail identity and pain.001 integrity but cannot transmit bank instructions.
    'RB-VECTOR-ZULU-STANDARD-BANK-H2H-001',
    // Read-only attestation of the fixed, already-deployed executor digest.
    // It cannot create rollout Jobs or mutate Kubernetes resources.
    'RB-PHASE0-EXECUTOR-BRINGUP-001',
    // Complete governance/evidence control register. It cannot deploy services,
    // move money, settle, sign, approve, or grant authority.
    'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001',
    // Infrastructure-only self-update. Still requires a fresh RS256 envelope,
    // exact phrase, PNR Armed/kill-switch clear, and execution intent.
    'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
    // Exact ConfigMap-only catalogue reconciliation. It preserves unknown MCP
    // entries, cannot delete resources, and restores the byte-exact original
    // catalogue on failure. PNR, RS256, nonce, phrase, and intent remain required.
    'RB-MCP-CATALOG-SYNC-001',
    // Build-only: creates two reviewed, SHA-tagged ACR images and an immutable
    // receipt. It exposes no deployment path and remains PNR/RS256/intent gated.
    'RB-GLOBALPIPELINES-IMAGE-BUILD-001',
    // Build-only: creates one exact-source PaymentReconciliation image and an
    // immutable digest receipt. It exposes no Kubernetes or rollout path.
    'RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001',
    // Build-only: creates one exact-current-main KorePulse image and an immutable
    // receipt. Its separately registered AKS rollout remains blocked by the freeze.
    'RB-KOREPULSE-IMAGE-BUILD-001',
    // Build-only: creates source-bound KoreOracle backend and MCP images and an
    // immutable receipt. Deployment remains under the separate repair runbook.
    'RB-KOREORACLE-IMAGE-BUILD-001',
    // Build-only: creates one exact-current-main KoreVaults MCP image and an
    // immutable receipt. The separate rollout remains blocked by the freeze.
    'RB-KOREVAULTS-IMAGE-BUILD-001',
    // Build-only: creates the exact-source dedicated approvals host image and an
    // immutable receipt. It cannot run migrations or mutate AKS resources.
    'RB-TEAMS-APPROVALS-IMAGE-BUILD-001',
    // Fixed-target repair: creates only the dedicated Teams approvals subscription
    // after canonical namespace/topic and Workload Identity role verification.
    'RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001',
    // Bootstrap repair: expands only the full infrastructure audit topic without
    // reading or deleting messages; audit records route explicitly to quest-decision-log.
    'RB-AUDIT-TOPIC-CAPACITY-REPAIR-001',
    // Bootstrap repair: expands only the full infrastructure events topic without
    // reading, deleting, expiring, or changing retention; audit records use the
    // independent quest-decision-log topic.
    'RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001',
    // Build-only: creates reviewed KoreOrchestrator and KoreAudit images with
    // immutable digest, SPDX SBOM, and GitHub provenance evidence. No deploy path.
    'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001',
    // Build-only: creates the reviewed Treasury mirror, TOS, MCP, and executor
    // images. The separately registered rollout remains blocked by the freeze.
    'RB-TREASURY-MIRROR-IMAGE-BUILD-001',
    // Build-only: creates reviewed KoreOrchestrator and KoreAudit images and a
    // correlation-bound immutable receipt. It exposes no deployment path.
    'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001',
    // Non-value-bearing MT199/pacs.028 status inquiries only. The dispatcher
    // forces SWIFT_LIVE_OUTBOUND=false and still requires PNR, RS256 approval,
    // exact confirmation, digest-pinned images, and a Key Vault-backed endpoint.
    'RB-SWIFT-CONFIRMATION-ESCALATION-TX-001',
]);
function evaluateChangeFreeze(runbookId, freezeValue = process.env['KORENET_CHANGE_FREEZE']) {
    if (freezeValue !== 'true')
        return { allowed: true, freezeActive: false };
    if (PHASE_ZERO_ALLOWED_RUNBOOKS.has(runbookId))
        return { allowed: true, freezeActive: true };
    return {
        allowed: false,
        freezeActive: true,
        reason: 'CHANGE_FREEZE_ACTIVE',
        detail: `Runbook ${runbookId} is outside the Phase 0 containment allow-list`,
    };
}
//# sourceMappingURL=changeFreeze.js.map