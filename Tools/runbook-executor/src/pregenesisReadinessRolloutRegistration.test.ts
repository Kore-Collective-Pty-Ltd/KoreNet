import fs from 'fs';
import path from 'path';

const root = path.resolve(__dirname, '../../..');
const read = (relativePath: string): string =>
  fs.readFileSync(path.join(root, relativePath), 'utf8');

describe('Pre-genesis readiness rollout registration', () => {
  const runbookId = 'RB-PREGENESIS-READINESS-ROLLOUT-001';
  const index = read('Tools/runbook-executor/src/index.ts');

  it('binds the governed executor catalog and dispatch path', () => {
    expect(index).toContain('const PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID =');
    const registrationStart = index.indexOf(
      'runbookId: PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID'
    );
    expect(registrationStart).toBeGreaterThan(0);
    const registration = index.slice(registrationStart, registrationStart + 2200);
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('executable: true');
    expect(registration).toContain("optionalParams: ['execute', 'targetReplicas']");
    expect(registration).toContain('movesMoney: false');
    expect(registration).toContain('setsCustomerVisible: false');
    expect(registration).toContain("risk: 'HIGH'");
    expect(registration).toContain("registrationStatus: 'ACTIVE'");
    expect(registration).toContain("implementationStatus: 'READY'");
    expect(index).toContain(
      "scriptPath: 'Scripts/rb_pregenesis_readiness_rollout_001.py'"
    );
    expect(index).toContain(
      '} else if (runbookId === PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID)'
    );
    expect(index).toContain(
      "path.join('Scripts', 'rb_pregenesis_readiness_rollout_001.py')"
    );
  });

  /**
   * The rollout asserts the live image and the pinned Argo revision before changing
   * anything, so a concurrent rollout aborts rather than overwrites.
   */
  it('requires the preconditions it asserts against', () => {
    const registrationStart = index.indexOf(
      'runbookId: PREGENESIS_READINESS_ROLLOUT_RUNBOOK_ID'
    );
    const registration = index.slice(registrationStart, registrationStart + 2200);
    for (const param of [
      "'image'",
      "'expectedCurrentImage'",
      "'expectedArgoRevision'",
      "'executionIntentObject'",
    ]) {
      expect(registration).toContain(param);
    }
  });

  it('stages the spec and the handler into the executor build context', () => {
    const stager = read('Scripts/deploy/stage-runbook-executor-context.ps1');
    for (const binding of [
      'Scripts/rb_pregenesis_readiness_rollout_001.py',
      `config/runbooks/${runbookId}.yaml`,
    ]) {
      expect(stager).toContain(binding);
    }
  });

  /**
   * Staging alone does not put the handler in the image - the Dockerfile copies runbook
   * handlers by name, and dispatch calls assertHandlerPresent at runtime.
   */
  it('copies the spec and the handler into the image', () => {
    const dockerfile = read('Tools/runbook-executor/Dockerfile');
    for (const binding of [
      'Scripts/rb_pregenesis_readiness_rollout_001.py',
      `config/runbooks/${runbookId}.yaml`,
    ]) {
      expect(dockerfile).toContain(binding);
    }
  });

  it('is registered and gated in its spec', () => {
    const spec = read(`config/runbooks/${runbookId}.yaml`);
    expect(spec).toContain('status: ACTIVE');
    expect(spec).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${runbookId}"`);
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('dryRunByDefault: false');
    expect(spec).toContain('amendedBy: owner-directive-2026-11-22');
    expect(spec).toContain('executablePosture: live-production');
    expect(spec).toContain('immutableImageRequired: true');
    expect(spec).toContain('movesMoney: false');
  });

  /**
   * Advancing the pinned Argo revision would sync every other change on that commit,
   * which is why the runbook takes an image-only ignore rule instead.
   */
  it('never advances the Argo revision pin', () => {
    const spec = read(`config/runbooks/${runbookId}.yaml`);
    expect(spec).toContain('directArgoRevisionAdvance: prohibited');
    const handler = read('Scripts/rb_pregenesis_readiness_rollout_001.py');
    expect(handler).not.toContain('targetRevision=');
  });

  it('has a handler on disk for the registered script path', () => {
    expect(
      fs.existsSync(
        path.join(root, 'Scripts', 'rb_pregenesis_readiness_rollout_001.py')
      )
    ).toBe(true);
  });
});
