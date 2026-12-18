import { scriptRunbookCliArgs, scriptRunbookLiveWorkflow } from './scriptRunbookCli';

const corr = 'f20ca8de-2d7f-473e-9576-98a89df69f08';

describe('scriptRunbookCliArgs', () => {
  it('passes argparse flags to CLI-only handlers', () => {
    expect(scriptRunbookCliArgs('RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001', corr, 'PHRASE', {
      execute: true, sourceSha: 'a'.repeat(40), scriptSha256: 'b'.repeat(64),
    })).toEqual([
      '--correlation-id', corr, '--confirmation-phrase', 'PHRASE', '--execute',
      '--source-sha', 'a'.repeat(40), '--script-sha256', 'b'.repeat(64),
    ]);
  });

  it('defaults to dry run and omits pins a handler does not accept', () => {
    expect(scriptRunbookCliArgs('RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001', corr, 'PHRASE', {
      execute: 'true', sourceSha: 'a'.repeat(40),
    })).toEqual(['--correlation-id', corr, '--confirmation-phrase', 'PHRASE']);
  });

  it('adds no argv for environment-driven handlers', () => {
    expect(scriptRunbookCliArgs('RB-DEPLOY-001', corr, 'PHRASE', { execute: true })).toEqual([]);
  });
});

describe('scriptRunbookLiveWorkflow', () => {
  it('binds each CLI-only bootstrap to its GitHub workflow', () => {
    expect(scriptRunbookLiveWorkflow('RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001')).toBe('executor-graph-user-read-bootstrap.yml');
    expect(scriptRunbookLiveWorkflow('RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001')).toBe('runbook-executor-graph-identity.yml');
  });

  it('leaves environment-driven handlers executable in the executor', () => {
    expect(scriptRunbookLiveWorkflow('RB-SOMETHING-ENV-DRIVEN-001')).toBeUndefined();
  });
});
