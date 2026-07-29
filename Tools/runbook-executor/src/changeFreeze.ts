export type ChangeFreezeDecision =
  | { allowed: true; freezeActive: boolean }
  | { allowed: false; freezeActive: true; reason: 'CHANGE_FREEZE_ACTIVE'; detail: string };

const PHASE_ZERO_ALLOWED_RUNBOOKS = new Set([
  'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612',
  'RB-GOLIVE-REMEDIATION-VALIDATE-001',
  'RB-ONE-KORE-BLUEPRINT-VALIDATE-20260614',
  // Verification-only: validates durable proposal and instruction completeness.
  // It cannot call payment, settlement, ledger, or bank execution APIs.
  'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
  // Infrastructure-only self-update. Still requires a fresh RS256 envelope,
  // exact phrase, PNR Armed/kill-switch clear, and execution intent.
  'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
<<<<<<< HEAD
=======
  // Non-money-moving deployment of the maker-checker force-settlement gate.
  // The runbook remains independently gated by PNR, a fresh RS256 approval
  // envelope, exact confirmation phrase, execution intent, immutable source/
  // image binding, health checks, and automatic rollback.
  'RB-FORCE-SETTLEMENT-M365-DEPLOY-001',
>>>>>>> origin/main
  // Non-value-bearing MT199/pacs.028 status inquiries only. The dispatcher
  // forces SWIFT_LIVE_OUTBOUND=false and still requires PNR, RS256 approval,
  // exact confirmation, digest-pinned images, and a Key Vault-backed endpoint.
  'RB-SWIFT-CONFIRMATION-ESCALATION-TX-001',
]);

export function evaluateChangeFreeze(
  runbookId: string,
  freezeValue = process.env['KORENET_CHANGE_FREEZE'],
): ChangeFreezeDecision {
  if (freezeValue !== 'true') return { allowed: true, freezeActive: false };
  if (PHASE_ZERO_ALLOWED_RUNBOOKS.has(runbookId)) return { allowed: true, freezeActive: true };
  return {
    allowed: false,
    freezeActive: true,
    reason: 'CHANGE_FREEZE_ACTIVE',
    detail: `Runbook ${runbookId} is outside the Phase 0 containment allow-list`,
  };
}