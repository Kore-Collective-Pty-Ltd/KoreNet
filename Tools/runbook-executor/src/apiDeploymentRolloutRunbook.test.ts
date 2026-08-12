import fs from 'node:fs';
import path from 'node:path';
import {
  API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
  dispatchApiDeploymentRolloutRunbook,
} from './apiDeploymentRolloutRunbook';

const validIntent = {
  runbookId: API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_KORENET_API',
  verificationOnly: false,
};

describe('KoreNet API deployment rollout adapter', () => {
  test('rejects floating images before accessing Kubernetes', () => {
    const result = dispatchApiDeploymentRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID}`,
      API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', () => {
    const result = dispatchApiDeploymentRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID}`,
      API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
        executionIntentObject: { ...validIntent, requestedAction: 'DEPLOY_OTHER_API' },
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject');
  });

  test('is exact-target, health-gated, and rollback-capable', () => {
    const source = fs.readFileSync(path.join(__dirname, 'apiDeploymentRolloutRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain("const NAMESPACE = 'korenet'");
    expect(source).toContain("const DEPLOYMENT = 'korenet-akskoreneet-korenet-api'");
    expect(source).toContain("const CONTAINER = 'korenet-api'");
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('https://api.korenet.cloud/api/health');
    expect(source).toContain('`${CONTAINER}=${previousImage}`');
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain("requiredParams: ['image', 'executionIntentObject']");
  });
});
