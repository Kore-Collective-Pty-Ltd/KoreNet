import fs from 'node:fs';
import path from 'node:path';
import {
  API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
  dispatchApiDeploymentRolloutRunbook,
  readyPodAttestsImage,
} from './apiDeploymentRolloutRunbook';

const validIntent = {
  runbookId: API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_KORENET_API',
  verificationOnly: false,
};

describe('KoreNet API deployment rollout adapter', () => {
  test('attests only the image digest of a Ready target container', () => {
    const rollbackImage = `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`;
    const pods = {
      items: [{
        status: {
          conditions: [{ type: 'Ready', status: 'True' }],
          containerStatuses: [{
            name: 'korenet-api',
            ready: true,
            imageID: `docker-pullable://${rollbackImage}`,
          }],
        },
      }],
    };

    expect(readyPodAttestsImage(pods, rollbackImage)).toBe(true);
    expect(readyPodAttestsImage(pods, `korenetsacr.azurecr.io/korenet-api@sha256:${'c'.repeat(64)}`)).toBe(false);
    pods.items[0].status.conditions[0].status = 'False';
    expect(readyPodAttestsImage(pods, rollbackImage)).toBe(false);
  });

  test('rejects floating images before accessing Kubernetes', () => {
    const result = dispatchApiDeploymentRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID}`,
      API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects a missing immutable rollback image before accessing Kubernetes', () => {
    const result = dispatchApiDeploymentRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID}`,
      API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('rollbackImage must be an immutable');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', () => {
    const result = dispatchApiDeploymentRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID}`,
      API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,
      {
        image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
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
    expect(source).toContain("'app.kubernetes.io/instance=korenet-akskoreneet,app.kubernetes.io/name=korenet-api'");
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('https://api.korenet.cloud/api/health');
    expect(source).toContain('rollbackImage is not attested by a Ready target deployment pod');
    expect(source).toContain("const VECTOR_ZULU_SECRET = 'korenet-api-vector-zulu-credentials'");
    expect(source).toContain("const AGENT_AUTH_SECRET = 'korenet-akskoreneet-korenet-api-vector-zulu-credentials'");
    expect(source).toContain("const AGENT_AUTH_SECRET_KEY = 'AGENT_AUTH_KEY'");
    expect(source).toContain("name: AGENT_AUTH_SECRET, key: AGENT_AUTH_SECRET_KEY");
    expect(source).not.toContain("objectName: 'AGENT-AUTH-KEY'");
    expect(source).toContain("'patch', 'secretproviderclass', VECTOR_ZULU_SPC");
    expect(source).toContain('`${CONTAINER}=${rollbackImage}`');
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain("requiredParams: ['image', 'rollbackImage', 'executionIntentObject']");
  });
});
