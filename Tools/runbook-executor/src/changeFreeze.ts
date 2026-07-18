export type ChangeFreezeDecision =
  | { allowed: true; freezeActive: boolean }
  | { allowed: false; freezeActive: true; reason: 'CHANGE_FREEZE_ACTIVE'; detail: string };

const PHASE_ZERO_ALLOWED_RUNBOOKS = new Set([
  'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612',
  'RB-GOLIVE-REMEDIATION-VALIDATE-20260613',
  'RB-ONE-KORE-BLUEPRINT-VALIDATE-20260614',
  // Verification-only: validates durable proposal and instruction completeness.
  // It cannot call payment, settlement, ledger, or bank execution APIs.
  'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1',
  // Infrastructure-only self-update. Still requires a fresh RS256 envelope,
  // exact phrase, PNR Armed/kill-switch clear, and execution intent.
  'RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03',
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