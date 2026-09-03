import fs from 'node:fs';
import path from 'node:path';
import {
  DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
  dispatchDefaultKoreNetApiRolloutRunbook,
} from './defaultKoreNetApiRolloutRunbook';

const validIntent = {
  runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
  requestedAction: 'DEPLOY_DEFAULT_KORENET_API',
  verificationOnly: false,
};

describe('default KoreNet API rollout adapter', () => {
  test('rejects floating images before accessing Kubernetes', async () => {
    const result = await dispatchDefaultKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image: 'korenetsacr.azurecr.io/korenet-api:latest',
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
        executionIntentObject: validIntent,
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects mismatched execution intent before accessing Kubernetes', async () => {
    const result = await dispatchDefaultKoreNetApiRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID}`,
      DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID,
      {
        image: `korenetsacr.azurecr.io/korenet-api@sha256:${'a'.repeat(64)}`,
        rollbackImage: `korenetsacr.azurecr.io/korenet-api@sha256:${'b'.repeat(64)}`,
        executionIntentObject: { ...validIntent, requestedAction: 'DEPLOY_OTHER_API' },
      },
    );

    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject');
  });

  test('is restricted to the default KoreNet API deployment', () => {
    const source = fs.readFileSync(path.join(__dirname, 'defaultKoreNetApiRolloutRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain("const NAMESPACE = 'default'");
    expect(source).toContain("const DEPLOYMENT = 'korenet-korenet-api'");
    expect(source).toContain("const CONTAINER = 'korenet-korenet-api'");
    expect(source).toContain("const SELECTOR = 'app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korenet-api'");
    expect(source).toContain("import { runAsyncProcess } from './asyncProcess'");
    expect(source).not.toContain('spawnSync');
    expect(source).toContain('await fetch(url, { signal: AbortSignal.timeout(20_000) })');
    expect(source).not.toContain("'curl'");
    expect(source).toContain('rollbackImage, CONTAINER');
    expect(source).toContain('1_000_000');
    expect(source).not.toContain("parameters['namespace']");
    expect(source).not.toContain("parameters['deployment']");
    expect(source).toContain("'--dry-run=server'");
    expect(source).toContain('rollbackImage is not attested by a Ready target deployment pod');
    expect(source).toContain('http://korenet-api.default.svc.cluster.local:8080/health');
    expect(source).toContain("const FNB_ACCOUNT_BINDINGS = ['FNB__TreasuryAccountId', 'FNB__CorporateAccountId']");
    expect(source).toContain("secretKeyRef: { name: 'korenet-secrets', key: name }");
    expect(source).toContain("{ name, $patch: 'delete' }");
    expect(source).toContain('bindingsVerified');
    expect(source).toContain("'--type=strategic', '--patch', rollbackPatch");
    expect(index).toContain('runbookId: DEFAULT_KORENET_API_ROLLOUT_RUNBOOK_ID');
    expect(index).toContain("requiredParams: ['image', 'rollbackImage', 'executionIntentObject']");
  });
});