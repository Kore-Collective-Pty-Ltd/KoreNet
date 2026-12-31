import { execFile as execFileCallback } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import {
  classifyConflictPath,
  inspectMergeInRepository,
  orderPullRequestDependencies,
} from './gitReconciliation.js';

jest.setTimeout(30_000);

const execFile = promisify(execFileCallback);

async function git(repositoryPath: string, ...args: string[]): Promise<string> {
  const result = await execFile('git', args, { cwd: repositoryPath, shell: false, windowsHide: true });
  return result.stdout.trim();
}

async function commitFile(repositoryPath: string, filename: string, contents: string, message: string): Promise<string> {
  const filePath = join(repositoryPath, filename);
  await mkdir(dirname(filePath), { recursive: true });
  await writeFile(filePath, contents, 'utf8');
  await git(repositoryPath, 'add', '--', filename);
  await git(repositoryPath, 'commit', '-m', message);
  return git(repositoryPath, 'rev-parse', 'HEAD');
}

describe('git reconciliation analysis', () => {
  let repositoryPath: string;

  beforeEach(async () => {
    repositoryPath = await mkdtemp(join(tmpdir(), 'korenet-git-engine-test-'));
    await git(repositoryPath, 'init', '-b', 'main');
    await git(repositoryPath, 'config', 'user.name', 'Git Reconciliation Tests');
    await git(repositoryPath, 'config', 'user.email', 'git-reconciliation-tests@invalid.example');
    await commitFile(repositoryPath, 'README.md', 'base\n', 'base');
  });

  afterEach(async () => {
    await rm(repositoryPath, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  });

  test('analyzes clean divergent branches with a real isolated worktree and preserves branch refs', async () => {
    const baseSha = await git(repositoryPath, 'rev-parse', 'HEAD');
    await git(repositoryPath, 'checkout', '-b', 'feature/clean');
    const sourceSha = await commitFile(repositoryPath, 'src/feature.ts', 'export const ready = true;\n', 'feature change');
    await git(repositoryPath, 'checkout', 'main');
    const targetSha = await commitFile(repositoryPath, 'docs/target.md', 'target change\n', 'target change');

    const result = await inspectMergeInRepository(repositoryPath, sourceSha, targetSha);

    expect(result.commonAncestorSha).toBe(baseSha);
    expect(result.sourceCommitsAhead).toBe(1);
    expect(result.targetCommitsAhead).toBe(1);
    expect(result.mergeable).toBe(true);
    expect(result.conflicts).toEqual([]);
    expect(await git(repositoryPath, 'rev-parse', 'feature/clean')).toBe(sourceSha);
    expect(await git(repositoryPath, 'rev-parse', 'main')).toBe(targetSha);
    expect(await git(repositoryPath, 'worktree', 'list', '--porcelain')).not.toContain('korenet-git-reconcile-worktree-');
  });

  test('classifies conflicting authorization files for security-owner review without resolving them', async () => {
    await commitFile(repositoryPath, 'config/authorization-policy.json', '{"requiredRole":"reader"}\n', 'initial policy');
    const policyBase = await git(repositoryPath, 'rev-parse', 'HEAD');
    await git(repositoryPath, 'checkout', '-b', 'feature/policy');
    const sourceSha = await commitFile(repositoryPath, 'config/authorization-policy.json', '{"requiredRole":"operator"}\n', 'source policy');
    await git(repositoryPath, 'checkout', 'main');
    const targetSha = await commitFile(repositoryPath, 'config/authorization-policy.json', '{"requiredRole":"owner"}\n', 'target policy');

    const result = await inspectMergeInRepository(repositoryPath, sourceSha, targetSha);

    expect(result.commonAncestorSha).toBe(policyBase);
    expect(result.mergeable).toBe(false);
    expect(result.conflicts).toEqual([{
      path: 'config/authorization-policy.json',
      category: 'authorization-policy',
      classification: 'SECURITY_OWNER_REVIEW',
      automaticResolution: false,
      reviewRequired: true,
    }]);
  });

  test('rejects non-pinned commit identifiers before invoking Git', async () => {
    await expect(inspectMergeInRepository(repositoryPath, 'main', 'HEAD')).rejects.toThrow(
      'full 40-character commit SHAs',
    );
  });

  test('classifies protected financial-control conflicts and language categories', () => {
    expect(classifyConflictPath('services/payment/PaymentPolicy.cs').classification).toBe('SECURITY_OWNER_REVIEW');
    expect(classifyConflictPath('.github/agents/benjii-prime.agent.md').category).toBe('authorization-policy');
    expect(classifyConflictPath('Tools/mcp-server/src/index.ts').category).toBe('typescript-javascript');
    expect(classifyConflictPath('db/migrations/20261231_add_index.sql').category).toBe('sql-migration');
  });

  test('orders stacked PR dependencies and surfaces dependency cycles', () => {
    const ordered = orderPullRequestDependencies([
      { number: 12, body: 'Depends-On: #11\n', },
      { number: 11, body: null },
      { number: 13, body: 'Blocked-By: #12\n' },
    ]);
    expect(ordered.sequence).toEqual([11, 12, 13]);
    expect(ordered.dependencies).toEqual({ 12: [11], 11: [], 13: [12] });
    expect(ordered.cycles).toEqual([]);

    const cyclic = orderPullRequestDependencies([
      { number: 21, body: 'Depends-On: #22\n' },
      { number: 22, body: 'Depends-On: #21\n' },
    ]);
    expect(cyclic.cycles).toEqual([[21, 22, 21]]);
  });
});
