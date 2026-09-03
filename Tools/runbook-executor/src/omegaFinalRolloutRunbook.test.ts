import {
  dispatchOmegaFinalRolloutRunbook,
  FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
  MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
  MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
  type CommandResult,
} from './omegaFinalRolloutRunbook';

const digest = (repo: string, value: string) =>
  `korenetsacr.azurecr.io/${repo}@sha256:${value.repeat(64)}`;

function parameters(runbookId: string, image: string, rollbackImage: string) {
  return {
    image,
    rollbackImage,
    sourceCommit: 'a'.repeat(40),
    rollbackOnFailure: true,
    executionIntentObject: {
      runbookId,
      requestedAction: runbookId === FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID
        ? 'ROLLOUT_FASTAPI_AUTONOMY_OMEGAFINAL'
        : runbookId === MCP_GITHUB_ROLLOUT_RUNBOOK_ID
          ? 'ROLLOUT_MCP_GITHUB'
          : 'ROLLOUT_MCP_GOLIVE_SCOPE_REPAIR',
      verificationOnly: false,
      movesMoney: false,
    },
  };
}

function runnerFor(container: string, rollbackImage: string): (args: string[]) => CommandResult {
  return (args) => {
    if (args.includes('pods')) {
      return {
        status: 0,
        stdout: JSON.stringify({
          items: [{
            status: {
              conditions: [{ type: 'Ready', status: 'True' }],
              containerStatuses: [{
                name: container,
                ready: true,
                imageID: `docker-pullable://${rollbackImage}`,
              }],
            },
          }],
        }),
        stderr: '',
      };
    }
    if (args.includes('configmap') && args.includes('get')) {
      return { status: 0, stdout: 'api://korenet-api/.default', stderr: '' };
    }
    if (args.includes('deployment') && args.includes('get')) {
      return { status: 0, stdout: rollbackImage, stderr: '' };
    }
    return { status: 0, stdout: 'ok', stderr: '' };
  };
}

describe('OmegaFinal exact-target rollouts', () => {
  test.each([
    [
      FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
      'korenet/korenet-infrastructure-fastapi',
      'korenet-infrastructure-fastapi',
    ],
    [MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, 'mcp/golive', 'mcp-golive'],
    [MCP_GITHUB_ROLLOUT_RUNBOOK_ID, 'mcp/github', 'mcp-github'],
  ])('accepts a valid immutable dry-run for %s', (runbookId, repo, container) => {
    const image = digest(repo, 'a');
    const rollbackImage = digest(repo, 'b');
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      runbookId,
      parameters(runbookId, image, rollbackImage),
      runnerFor(container, rollbackImage),
    );
    expect(result.status).toBe('COMPLETED');
    expect(result.stdoutTail).toContain('DRY_RUN');
  });

  test('rejects floating FastAPI images before Kubernetes mutation', () => {
    const rollbackImage = digest('korenet/korenet-infrastructure-fastapi', 'b');
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
      parameters(
        FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID,
        'korenetsacr.azurecr.io/korenet/korenet-infrastructure-fastapi:latest',
        rollbackImage,
      ),
      runnerFor('korenet-infrastructure-fastapi', rollbackImage),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('immutable');
  });

  test('rejects caller-controlled target fields', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage), namespace: 'default' },
      runnerFor('mcp-golive', rollbackImage),
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('fixed by the runbook');
  });

  test('accepts a tagged live spec when a Ready pod attests the rollback digest', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const base = runnerFor('mcp-golive', rollbackImage);
    const runner = (args: string[]) => {
      if (args.includes('deployment') && args.includes('get')) {
        return {
          status: 0,
          stdout: 'korenetsacr.azurecr.io/mcp/golive:20260719-showerr-fix',
          stderr: '',
        };
      }
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage),
      runner,
    );
    expect(result.status).toBe('COMPLETED');
  });

  test('rolls back image and scope after mcp-golive health failure', () => {
    const image = digest('mcp/golive', 'a');
    const rollbackImage = digest('mcp/golive', 'b');
    const calls: string[][] = [];
    const base = runnerFor('mcp-golive', rollbackImage);
    const runner = (args: string[]) => {
      calls.push(args);
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID, image, rollbackImage), execute: true },
      runner,
      () => ({ status: 1, stdout: '', stderr: 'health failed' }),
    );
    expect(result.status).toBe('FAILED');
    expect(calls.some((args) => args.includes(`${'mcp-golive'}=${rollbackImage}`))).toBe(true);
    expect(calls.filter((args) => args.includes('configmap') && args.includes('patch')).length).toBeGreaterThanOrEqual(3);
  });

  test('rolls back GitHub MCP when authenticated readiness fails', () => {
    const image = digest('mcp/github', 'a');
    const rollbackImage = digest('mcp/github', 'b');
    const calls: string[][] = [];
    const base = runnerFor('mcp-github', rollbackImage);
    const runner = (args: string[]) => {
      calls.push(args);
      return base(args);
    };
    const result = dispatchOmegaFinalRolloutRunbook(
      'corr',
      MCP_GITHUB_ROLLOUT_RUNBOOK_ID,
      { ...parameters(MCP_GITHUB_ROLLOUT_RUNBOOK_ID, image, rollbackImage), execute: true },
      runner,
      () => ({
        status: 0,
        stdout: JSON.stringify({ status: 'not ready', githubAppAuthenticated: false }),
        stderr: '',
      }),
    );
    expect(result.status).toBe('FAILED');
    expect(calls.some((args) => args.includes(`mcp-github=${rollbackImage}`))).toBe(true);
  });
});