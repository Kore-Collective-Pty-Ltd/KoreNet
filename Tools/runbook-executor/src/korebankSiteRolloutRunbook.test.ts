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

  test('rejects the retired banking-portal repository', () => {
    const result = dispatchKoreBankSiteRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID}`,
      KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
      { ...validParameters, bankingImage: `korenetsacr.azurecr.io/banking-portal@sha256:${'a'.repeat(64)}` },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('korebank-portal');
  });

  test('accepts the repository the runbook script and production both use', () => {
    const adapter = fs.readFileSync(path.join(__dirname, 'korebankSiteRolloutRunbook.ts'), 'utf8');
    const script = fs.readFileSync(
      path.resolve(__dirname, '..', '..', '..', 'Scripts', 'rb_korebank_site_rollout_001.py'),
      'utf8',
    );

    const adapterRepo = /korenetsacr\\?\.azurecr\\?\.io\\?\/([a-z0-9-]+)@sha256/.exec(adapter)?.[1];
    const scriptRepo = /korenetsacr\\?\.azurecr\\?\.io\/([a-z0-9-]+)@sha256/.exec(script)?.[1];

    expect(adapterRepo).toBe('korebank-portal');
    expect(scriptRepo).toBe('korebank-portal');
    expect(adapterRepo).toBe(scriptRepo);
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

  test.each([
    { rolloutScope: 'fleet' },
    { execute: 'true' },
    { rolloutScope: 'both-sites-images' },
    {
      rolloutScope: 'both-sites-images',
      executionIntentObject: { ...validParameters.executionIntentObject, rolloutScope: 'both-sites-images' },
    },
  ])('rejects invalid or unbound rollout selection without spawning', (overrides) => {
    const result = dispatchKoreBankSiteRolloutRunbook(
      'corr',
      `CONFIRM RUNBOOK EXECUTION: ${KOREBANK_SITE_ROLLOUT_RUNBOOK_ID}`,
      KOREBANK_SITE_ROLLOUT_RUNBOOK_ID,
      { ...validParameters, ...overrides },
    );
    expect(result.status).toBe('FAILED');
    expect(result.exitCode).toBe(2);
    expect(result.stdoutTail).toBe('');
  });
});
