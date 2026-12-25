import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(
    root,
    'config',
    'runbooks',
    'RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml',
  ),
  'utf8',
);

describe('KoreBank payroll release rollout registration', () => {
  test('registers a gated fixed-target immutable rollout', () => {
    expect(source).toContain("'RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001'");
    expect(source).toContain(
      'runbookId: KOREBANK_PAYROLL_RELEASE_ROLLOUT_RUNBOOK_ID',
    );
    expect(source).toContain(
      'runbookId === KOREBANK_PAYROLL_RELEASE_ROLLOUT_RUNBOOK_ID',
    );
    expect(source).toContain(
      "path.join('Scripts', 'rb_korebank_payroll_release_rollout_001.py')",
    );
    expect(dockerfile).toContain(
      'COPY Scripts/rb_korebank_payroll_release_rollout_001.py',
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml',
    );
    expect(spec).toContain('immutableTargetAndRollbackDigests');
    expect(spec).toContain('completeOwnedReadyPodSetAttestsRollbackDigest');
    expect(spec).toContain('uniqueNonTerminatingRunningPodsMatchDesiredReplicaCount');
    expect(spec).toContain('podReplicaSetDeploymentControllerUidChain');
    expect(spec).toContain('deploymentObservedGenerationAndReplicaCountsConverged');
    expect(spec).toContain('arbitraryTargetsAllowed: false');
    expect(spec).toContain('financialExecutionAllowed: false');
  });
});
