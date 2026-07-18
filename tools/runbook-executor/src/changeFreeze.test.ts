import { evaluateChangeFreeze } from './changeFreeze';

describe('evaluateChangeFreeze', () => {
  it('rejects ordinary runbooks while the Phase 0 freeze is active', () => {
    expect(evaluateChangeFreeze('RB-SETTLEMENT-RETRY-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only a containment runbook while the Phase 0 freeze is active', () => {
    expect(evaluateChangeFreeze('RB-PNR-GOLIVE-ROUTE-REPAIR-20260612', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
  });

  it('allows the verification-only Vector Zulu preflight without lifting the freeze', () => {
    expect(evaluateChangeFreeze('RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-SETTLEMENT-RETRY-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows governed executor self-rollout while ordinary settlement remains frozen', () => {
    expect(evaluateChangeFreeze('RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-SETTLEMENT-RETRY-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('does not invent a freeze when the setting is absent', () => {
    expect(evaluateChangeFreeze('RB-SETTLEMENT-RETRY-001', undefined)).toEqual({
      allowed: true,
      freezeActive: false,
    });
  });
});