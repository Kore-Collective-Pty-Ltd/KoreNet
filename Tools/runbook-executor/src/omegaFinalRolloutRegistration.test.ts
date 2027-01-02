import fs from 'node:fs';
import path from 'node:path';
import {
  FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
  KORENET_API_ROLLOUT_RUNBOOK_ID,
  KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
  KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
  MCP_BOB_ROLLOUT_RUNBOOK_ID,
  MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
  MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
  MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID,
  MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
  WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
} from './omegaFinalRolloutRunbook';

describe('OmegaFinal rollout registration', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

  test('packages the Bob contract and authenticated readiness client', () => {
    const dockerfile = fs.readFileSync(path.join(__dirname, '..', 'Dockerfile'), 'utf8');
    expect(dockerfile).toMatch(/install -y --no-install-recommends[^\n]*\bcurl\b/);
    expect(dockerfile).toContain('COPY config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml ./config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml');
    expect(fs.existsSync(path.join(__dirname, '..', '..', '..', 'config', 'runbooks', 'RB-MCP-BOB-ROLLOUT-001.yaml'))).toBe(true);
  });

  test.each([
    [
      MCP_BOB_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml',
      'MCP_BOB_ROLLOUT_RUNBOOK_ID',
    ],
    [
      FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml',
      'FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID',
    ],
    [
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-MCP-GOLIVE-SCOPE-ROLLOUT-001.yaml',
      'MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID',
    ],
    [
      MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-MCP-GITHUB-ROLLOUT-001.yaml',
      'MCP_GITHUB_ROLLOUT_RUNBOOK_ID',
    ],
    [
      MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-MCP-SOVEREIGN-GATEWAY-ROLLOUT-001.yaml',
      'MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID',
    ],
    [
      MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-MCP-PAYMENTS-ROLLOUT-001.yaml',
      'MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID',
    ],
    [
      WISE_PORTAL_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-WISE-PORTAL-ROLLOUT-001.yaml',
      'WISE_PORTAL_ROLLOUT_RUNBOOK_ID',
    ],
    [
      KORENET_API_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-KORENET-API-ROLLOUT-001.yaml',
      'KORENET_API_ROLLOUT_RUNBOOK_ID',
    ],
    [
      KORENET_NS_API_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-KORENET-NS-API-ROLLOUT-001.yaml',
      'KORENET_NS_API_ROLLOUT_RUNBOOK_ID',
    ],
    [
      KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID,
      'config/runbooks/RB-KORENET-AKSKORNEET-WISE-ROLLOUT-001.yaml',
      'KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID',
    ],
  ])('registers and dispatches %s', (_runbookId, specPath, marker) => {
    expect(index).toContain(`runbookId: ${marker}`);
    expect(index).toContain(`specPath: '${specPath}'`);
    expect(index).toContain("executionPath: 'in-process-exact-target-rollout'");
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain('dispatchOmegaFinalRolloutRunbook(');
  });

  test('keeps both runbooks behind arming and execution-intent gates', () => {
    for (const marker of [
      'FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID',
      'MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID',
      'MCP_BOB_ROLLOUT_RUNBOOK_ID',
      'MCP_GITHUB_ROLLOUT_RUNBOOK_ID',
      'MCP_SOVEREIGN_GATEWAY_ROLLOUT_RUNBOOK_ID',
      'MCP_PAYMENTS_ROLLOUT_RUNBOOK_ID',
      'WISE_PORTAL_ROLLOUT_RUNBOOK_ID',
      'KORENET_API_ROLLOUT_RUNBOOK_ID',
      'KORENET_NS_API_ROLLOUT_RUNBOOK_ID',
      'KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID',
    ]) {
      const registration = index.slice(index.indexOf(`runbookId: ${marker}`));
      expect(registration.slice(0, 1_800)).toContain('eligibleOnlyAfterArming: true');
      expect(registration.slice(0, 1_800)).toContain('executionIntentRequired: true');
      expect(registration.slice(0, 1_800)).toContain('movesMoney: false');
    }
  });
});
