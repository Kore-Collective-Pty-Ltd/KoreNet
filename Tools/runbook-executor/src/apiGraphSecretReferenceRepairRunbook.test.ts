import fs from 'node:fs';
import path from 'node:path';
import {
  API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID,
  dispatchApiGraphSecretReferenceRepairRunbook,
  graphReferencesMatch,
  graphSecretKeysArePopulated,
} from './apiGraphSecretReferenceRepairRunbook';

describe('KoreNet API Graph secret-reference repair runbook', () => {
  test('accepts only populated Graph secret keys', () => {
    const data = {
      MicrosoftGraph__TenantId: Buffer.from('tenant').toString('base64'),
      MicrosoftGraph__ClientId: Buffer.from('client').toString('base64'),
      MicrosoftGraph__ClientSecret: Buffer.from('secret').toString('base64'),
    };
    expect(graphSecretKeysArePopulated({ data })).toBe(true);
    expect(graphSecretKeysArePopulated({ data: { ...data, MicrosoftGraph__ClientSecret: '' } })).toBe(false);
  });

  test('verifies exact non-optional secret references', () => {
    const env = ['TenantId', 'ClientId', 'ClientSecret'].map((suffix) => ({
      name: `MicrosoftGraph__${suffix}`,
      valueFrom: {
        secretKeyRef: {
          name: 'korenet-secrets',
          key: `MicrosoftGraph__${suffix}`,
          optional: false,
        },
      },
    }));
    const deployment = {
      spec: { template: { spec: { containers: [{ name: 'korenet-api', env }] } } },
    };
    expect(graphReferencesMatch(deployment)).toBe(true);
    env[2].valueFrom.secretKeyRef.key = 'azure-client-secret';
    expect(graphReferencesMatch(deployment)).toBe(false);
  });

  test('rejects caller-controlled target parameters before Kubernetes access', () => {
    const result = dispatchApiGraphSecretReferenceRepairRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID}`,
      API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID,
      {
        namespace: 'default',
        executionIntentObject: {
          runbookId: API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID,
          requestedAction: 'REPAIR_KORENET_API_GRAPH_SECRET_REFERENCES',
          verificationOnly: false,
          movesMoney: false,
        },
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('unexpected parameters');
  });

  test('is exact-target, dry-run-first, health-gated, and rollback-capable', () => {
    const source = fs.readFileSync(path.join(__dirname, 'apiGraphSecretReferenceRepairRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    expect(source).toContain("const NAMESPACE = 'korenet'");
    expect(source).toContain("const DEPLOYMENT = 'korenet-akskoreneet-korenet-api'");
    expect(source).toContain("const SECRET = 'korenet-secrets'");
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('rollbackPatch');
    expect(source).toContain('https://api.korenet.cloud/api/health');
    expect(index).toContain('API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID');
  });
});