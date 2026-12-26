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

  it('allows the registered go-live remediation validator while Phase 0 is active', () => {
    expect(evaluateChangeFreeze('RB-GOLIVE-REMEDIATION-VALIDATE-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-GOLIVE-REMEDIATION-VALIDATE-20260613', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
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

  it('allows the non-transmitting Standard Bank H2H validator without lifting the freeze', () => {
    expect(evaluateChangeFreeze('RB-VECTOR-ZULU-STANDARD-BANK-H2H-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
  });

  it('allows the complete Bryan control register without enabling mutations', () => {
    expect(evaluateChangeFreeze('RB-BRYAN-FINAL-LAUNCH-COMPLETE-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-BRYAN-FINAL-LAUNCH-COMPLETE-002', 'true')).toMatchObject({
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

  it('allows only the exact governed MCP catalogue sync during Phase 0', () => {
    expect(evaluateChangeFreeze('RB-MCP-CATALOG-SYNC-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-MCP-CATALOG-SYNC-002', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
    expect(evaluateChangeFreeze('RB-SETTLEMENT-RETRY-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the governed GlobalPipelines image build without allowing rollout', () => {
    expect(evaluateChangeFreeze('RB-GLOBALPIPELINES-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-GLOBALPIPELINES-ROLLOUT-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the governed PaymentReconciliation image build', () => {
    expect(evaluateChangeFreeze('RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-PAYMENT-RECONCILIATION-ROLLOUT-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the governed KorePulse image build without allowing rollout', () => {
    expect(evaluateChangeFreeze('RB-KOREPULSE-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-KOREPULSE-ROLLOUT-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the KoreOracle image build without allowing repair rollout', () => {
    expect(evaluateChangeFreeze('RB-KOREORACLE-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-KOREORACLE-REPAIR-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the KoreVaults image build without allowing rollout', () => {
    expect(evaluateChangeFreeze('RB-KOREVAULTS-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-KOREVAULTS-ROLLOUT-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows the Teams approvals image build without allowing a deploy runbook', () => {
    expect(evaluateChangeFreeze('RB-TEAMS-APPROVALS-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-TEAMS-APPROVALS-DEPLOY-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the governed Treasury mirror image build without allowing rollout', () => {
    expect(evaluateChangeFreeze('RB-TREASURY-MIRROR-IMAGE-BUILD-001', 'true')).toEqual({
      allowed: true,
      freezeActive: true,
    });
    expect(evaluateChangeFreeze('RB-TREASURY-MIRROR-ROLLOUT-001', 'true')).toMatchObject({
      allowed: false,
      reason: 'CHANGE_FREEZE_ACTIVE',
    });
  });

  it('allows only the governed non-value SWIFT status-request path during Phase 0', () => {
    expect(evaluateChangeFreeze('RB-SWIFT-CONFIRMATION-ESCALATION-TX-001', 'true')).toEqual({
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
