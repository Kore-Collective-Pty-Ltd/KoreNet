import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const runbookId = 'RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001';

describe('NCD Portal StatefulSet rollout runbook registration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const handler = readFileSync(join(__dirname, 'ncdPortalRolloutRunbook.ts'), 'utf8');

  it('declares the exact runbook id', () => {
    expect(handler).toContain(
      `export const NCD_PORTAL_ROLLOUT_RUNBOOK_ID = '${runbookId}'`
    );
  });

  it('registers the executable HIGH non-money rollout contract', () => {
    const registrationStart = source.indexOf(
      'runbookId: NCD_PORTAL_ROLLOUT_RUNBOOK_ID,'
    );
    expect(registrationStart).toBeGreaterThan(0);
    const registrationEnd = source.indexOf(
      'runbookId: API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID,',
      registrationStart,
    );
    expect(registrationEnd).toBeGreaterThan(registrationStart);
    const registration = source.slice(registrationStart, registrationEnd);

    expect(registration).toContain("title: 'NCD Portal StatefulSet Rollout'");
    expect(registration).toContain('registered: true');
    expect(registration).toContain(
      "'RUNBOOK_DISABLE_NCD_PORTAL_STATEFULSET_ROLLOUT_001'",
    );
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain(
      "specPath: 'config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml'",
    );

    const requiredParamsStart = registration.indexOf('requiredParams: [');
    expect(requiredParamsStart).toBeGreaterThan(0);
    const requiredParamsEnd = registration.indexOf('],', requiredParamsStart);
    expect(requiredParamsEnd).toBeGreaterThan(requiredParamsStart);
    const requiredParams = registration.slice(requiredParamsStart, requiredParamsEnd);
    expect(requiredParams).toContain("'executionIntentObject'");
    expect(registration).toContain("optionalParams: ['dryRun', 'dry_run', 'rollbackSourceImage']");
  });

  it('dispatches the rollout and routes failures to the infrastructure error topic', () => {
    const dispatchStart = source.indexOf(
      '} else if (runbookId === NCD_PORTAL_ROLLOUT_RUNBOOK_ID)'
    );
    expect(dispatchStart).toBeGreaterThan(0);
    const dispatchEnd = source.indexOf(
      '} else if (runbookId === QUANTUM_SOVEREIGN_MESH_WIREUP_DEPLOY_RUNBOOK_ID)',
      dispatchStart,
    );
    expect(dispatchEnd).toBeGreaterThan(dispatchStart);
    const dispatch = source.slice(dispatchStart, dispatchEnd);

    expect(dispatch).toContain(
      'dispatchNcdPortalRolloutRunbook(corrId, runbookId, parameters)'
    );
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dispatch).toContain("'korenet-infrastructure-errors'");
  });

  it('restricts mutation to the immutable NCD Portal StatefulSet images', () => {
    expect(handler).toContain("const ALLOWED_STATEFUL_SET = 'ncd-portal'");
    expect(handler).toContain("const ALLOWED_CONTAINER = 'ncd-portal'");
    expect(handler).toContain(
      'const TARGET_IMAGE_PATTERN = /^korenetsacr\\.azurecr\\.io\\/korenet\\/ncd-portal:([0-9a-f]{40})$/'
    );
    expect(handler).toContain(
      '(!TARGET_IMAGE_PATTERN.test(rollbackImage) && !ROLLBACK_DIGEST_PATTERN.test(rollbackImage))'
    );
    expect(handler).toContain('current.image !== rollbackImage && current.image !== rollbackSourceImage && current.image !== targetImage');
    expect(handler).toContain('verifyRollbackDigest(kubectlRunner, current.image, rollbackImage)');
    expect(handler).toContain('verifyRollbackDigest(runner, rollbackImage, rollbackImage)');
    expect(handler).toContain('const restored = setImage(runner, rollbackImage)');
    expect(handler).not.toContain('setAccess');
    expect(handler).not.toContain('AUTH_ALLOW_ALL_M365_USERS');
    expect(handler).not.toContain('AUTH_REQUIRE_M365_DOMAIN');
    expect(handler).toContain("'set',\n    'image'");
    expect(handler).toContain("'rollout',\n    'status'");

    const mutationTargets = handler.match(/`statefulset\/\$\{[^`]+`/g) ?? [];
    expect(mutationTargets).toEqual([
      '`statefulset/${ALLOWED_STATEFUL_SET}`',
      '`statefulset/${ALLOWED_STATEFUL_SET}`',
    ]);
    expect(handler).not.toContain('deployment/${');
    expect(handler).not.toMatch(
      /\b(?:execute|dispatch|initiate|submit)\w*(?:payment|settlement)\w*\s*\(/i,
    );
  });
});
