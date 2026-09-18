import {
  dispatchKoreBankSiteRolloutRunbook,
  KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
} from './korebankSiteRolloutRunbook';
import fs from 'node:fs';
import path from 'node:path';

const validParameters = {
  bankingImage: `korenetsacr.azurecr.io/korebank-portal@sha256:${'a'.repeat(64)}`,
  pipelineMapSha256: 'b'.repeat(64),
  fleetInventorySha256: 'c'.repeat(64),
  operatorIdentity: 'bryan@korenet.cloud',
  reason: 'Deploy confirmed KoreBank site functionality',
  executionIntentObject: {
    runbookId: KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
    requestedAction: 'DEPLOY_KOREBANK_SITE',
    verificationOnly: false,
  },
};

describe('KoreBank site rollout adapter', () => {
  test('rejects floating banking images', () => {
    const result = dispatchKoreBankSiteRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID}`,
      KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
      { ...validParameters, bankingImage: 'korenetsacr.azurecr.io/korebank-portal:latest' },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects fleet mutation disguised as a different action', () => {
    const result = dispatchKoreBankSiteRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID}`,
      KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
      {
        ...validParameters,
        executionIntentObject: {
          ...validParameters.executionIntentObject,
          requestedAction: 'DEPLOY_FLEET',
        },
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('requestedAction');
  });

  test('is registered as non-financial and packages governed evidence', () => {
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
    const spec = fs.readFileSync(
      path.resolve(__dirname, '..', '..', '..', 'config', 'runbooks', 'RB-KOREBANK-SITE-ROLLOUT-001.yaml'),
      'utf8',
    );

    expect(index).toContain('runbookId: KOREBANK_SITE_ROLLOUT_RUNBOOK_ID');
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain('movesMoney: false');
    expect(spec).toContain('fleetMutation: false');
    expect(spec).toContain('cardsMutation: false');
    expect(dockerfile).toContain('COPY Scripts/rb_korebank_site_rollout_001.py');
    expect(dockerfile).toContain('COPY config/pipeline-project-domain-map.yaml');
    expect(dockerfile).toContain('COPY config/fleet/service-inventory.option3.yaml');
  });

  test('guards the same image repository as the Python rollout', () => {
    // These were anchored against different repositories, so no input satisfied
    // both and the runbook could not execute at all. Compared as source text:
    // a passing dispatch would spawn the real rollout.
    const adapter = fs.readFileSync(path.join(__dirname, 'korebankSiteRolloutRunbook.ts'), 'utf8');
    const script = fs.readFileSync(
      path.resolve(__dirname, '..', '..', '..', 'Scripts', 'rb_korebank_site_rollout_001.py'),
      'utf8',
    );
    const repository = /korenetsacr\\\.azurecr\\\.io\\?\/([A-Za-z0-9._-]+)@sha256:/;

    const inAdapter = adapter.match(repository);
    const inScript = script.match(repository);
    expect(inAdapter).not.toBeNull();
    expect(inScript).not.toBeNull();
    expect(inAdapter![1]).toBe(inScript![1]);
    expect(inAdapter![1]).toBe('korebank-portal');
  });

  test('rejects the retired banking-portal image repository', () => {
    const result = dispatchKoreBankSiteRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID}`,
      KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
      {
        ...validParameters,
        bankingImage: `korenetsacr.azurecr.io/banking-portal@sha256:${'a'.repeat(64)}`,
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('bankingImage');
  });
});