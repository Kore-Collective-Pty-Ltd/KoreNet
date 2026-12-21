import fs from 'node:fs';
import path from 'node:path';
import {
  dispatchPayLockXSiteDeployRunbook,
  PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
} from './paylockxSiteDeployRunbook';

const validParameters = {
  image: `korenetsacr.azurecr.io/korenet/paylockx-frontend@sha256:${'a'.repeat(64)}`,
  operatorIdentity: 'bryan@korenet.cloud',
  reason: 'Give paylockx.korenet.cloud a real backend',
  executionIntentObject: {
    runbookId: PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
    requestedAction: 'DEPLOY_PAYLOCKX_SITE',
    verificationOnly: false,
  },
};

const phrase = `CONFIRM RUNBOOK EXECUTION: ${PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID}`;

describe('PayLockX site deploy adapter', () => {
  test('rejects floating paylockx images', () => {
    const result = dispatchPayLockXSiteDeployRunbook(
      'corr',
      phrase,
      PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
      { ...validParameters, image: 'korenetsacr.azurecr.io/korenet/paylockx-frontend:latest' },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects the extra-s paylocksx repository', () => {
    const result = dispatchPayLockXSiteDeployRunbook(
      'corr',
      phrase,
      PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
      {
        ...validParameters,
        image: `korenetsacr.azurecr.io/korenet/paylocksx-frontend@sha256:${'a'.repeat(64)}`,
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects a different action disguised as this runbook', () => {
    const result = dispatchPayLockXSiteDeployRunbook(
      'corr',
      phrase,
      PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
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

  test('rejects verificationOnly true', () => {
    const result = dispatchPayLockXSiteDeployRunbook(
      'corr',
      phrase,
      PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID,
      {
        ...validParameters,
        executionIntentObject: {
          ...validParameters.executionIntentObject,
          verificationOnly: true,
        },
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('verificationOnly');
  });

  test('is registered as non-financial and packages its script', () => {
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
    const spec = fs.readFileSync(
      path.resolve(
        __dirname,
        '..',
        '..',
        '..',
        'config',
        'runbooks',
        'RB-PAYLOCKX-SITE-DEPLOY-001.yaml',
      ),
      'utf8',
    );

    expect(index).toContain('runbookId: PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID');
    expect(index).toContain("registrationStatus: 'ACTIVE'");
    expect(index).toContain("implementationStatus: 'READY'");
    expect(index).toContain('movesMoney: false');
    expect(spec).toContain('movesMoney: false');
    expect(dockerfile).toContain('COPY Scripts/rb_paylockx_site_deploy_001.py');
  });
});
