export type ChangeFreezeDecision =
  | { allowed: true; freezeActive: boolean }
  | { allowed: false; freezeActive: true; reason: 'CHANGE_FREEZE_ACTIVE'; detail: string };

const PHASE_ZERO_ALLOWED_RUNBOOKS = new Set([
  'RB-PNR-GOLIVE-ROUTE-REPAIR-20260612',
  'RB-GOLIVE-REMEDIATION-VALIDATE-20260613',
  'RB-ONE-KORE-BLUEPRINT-VALIDATE-20260614',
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