import { execFile as execFileCallback } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import type { Octokit } from '@octokit/rest';
import { z } from 'zod';

const execFile = promisify(execFileCallback);
const SHA_PATTERN = /^[0-9a-f]{40}$/i;
const REPO_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}\/[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
const BRANCH_PATTERN = /^(?!\/)(?!.*(?:\.\.|@\{))(?!.*\/\.)(?!.*\/$)(?!.*\.$)(?!.*\.lock$)[A-Za-z0-9._/-]{1,240}$/;
const GIT_TIMEOUT_MS = 120_000;
const GIT_MAX_BUFFER = 8 * 1024 * 1024;
const MAX_ESTATE_REPOSITORIES = 50;

export const reconcileRequestSchema = z.object({
  repo: z.string().regex(REPO_PATTERN),
  sourceBranch: z.string().regex(BRANCH_PATTERN),
  targetBranch: z.string().regex(BRANCH_PATTERN),
  sourceSha: z.string().regex(SHA_PATTERN),
  targetSha: z.string().regex(SHA_PATTERN),
  correlationId: z.string().uuid().optional(),
}).strict().refine((value) => value.sourceBranch !== value.targetBranch, {
  message: 'sourceBranch and targetBranch must be different',
});

export const repoRequestSchema = z.object({
  repo: z.string().regex(REPO_PATTERN),
  correlationId: z.string().uuid().optional(),
}).strict();

export const prRequestSchema = z.object({
  repo: z.string().regex(REPO_PATTERN),
  pullNumber: z.number().int().min(1),
  correlationId: z.string().uuid().optional(),
}).strict();

export const estateRequestSchema = z.object({
  correlationId: z.string().uuid().optional(),
}).strict();

export type ConflictClassification = 'MECHANICAL_REVIEW' | 'SECURITY_OWNER_REVIEW';
export type ConflictCategory =
  | 'authorization-policy'
  | 'financial-control'
  | 'dotnet'
  | 'python'
  | 'typescript-javascript'
  | 'sql-migration'
  | 'helm-kubernetes'
  | 'github-actions'
  | 'mcp-schema'
  | 'configuration-registry'
  | 'generated-artifact'
  | 'documentation'
  | 'other';

export interface ClassifiedConflict {
  path: string;
  category: ConflictCategory;
  classification: ConflictClassification;
  automaticResolution: false;
  reviewRequired: true;
}

export interface GitResult {
  code: number;
  stdout: string;
  stderr: string;
}

export type GitRunner = (cwd: string, args: string[], env?: NodeJS.ProcessEnv) => Promise<GitResult>;

const defaultGitRunner: GitRunner = async (cwd, args, env = {}) => {
  try {
    const result = await execFile('git', args, {
      cwd,
      env: {
        ...process.env,
        ...env,
        GIT_TERMINAL_PROMPT: '0',
        GIT_CONFIG_NOSYSTEM: '1',
        GIT_OPTIONAL_LOCKS: '0',
      },
      timeout: GIT_TIMEOUT_MS,
      maxBuffer: GIT_MAX_BUFFER,
      windowsHide: true,
      shell: false,
    });
    return { code: 0, stdout: result.stdout, stderr: result.stderr };
  } catch (error: unknown) {
    const failure = error as NodeJS.ErrnoException & { code?: number | string; stdout?: string; stderr?: string; killed?: boolean };
    if (failure.killed || failure.code === 'ETIMEDOUT') {
      throw new Error('Git reconciliation command exceeded its execution timeout');
    }
    if (typeof failure.code === 'number') {
      return { code: failure.code, stdout: failure.stdout ?? '', stderr: failure.stderr ?? '' };
    }
    throw new Error(`Git executable failed: ${failure.code ?? failure.message ?? 'unknown error'}`);
  }
};

function assertSuccess(result: GitResult, operation: string): string {
  if (result.code !== 0) {
    const detail = (result.stderr || result.stdout).trim().slice(-800);
    throw new Error(`${operation} failed with exit code ${result.code}${detail ? `: ${detail}` : ''}`);
  }
  return result.stdout.trim();
}

export function classifyConflictPath(filePath: string): ClassifiedConflict {
  const normalized = filePath.replace(/\\/g, '/').toLowerCase();
  const protectedSemantics =
    /(^|\/)(auth(?:entication)?|authorization|rbac|permissions?|polic(?:y|ies)|approvals?|financial-controls?|security|agents?|tool-grants?)(?:[-_.]|\/|$)/.test(normalized) ||
    /(payment|settlement|ledger|vault|runbook|kill.?switch|pnr|secret|credential|identity|workload.?identity)/.test(normalized);

  let category: ConflictCategory = 'other';
  if (protectedSemantics) {
    category = /(payment|settlement|ledger|vault|financial)/.test(normalized)
      ? 'financial-control'
      : 'authorization-policy';
  } else if (/\.(cs|csproj|sln|props|targets)$/i.test(normalized)) {
    category = 'dotnet';
  } else if (/\.py$/i.test(normalized)) {
    category = 'python';
  } else if (/\.(ts|tsx|js|jsx|mjs|cjs)$/i.test(normalized)) {
    category = 'typescript-javascript';
  } else if (/\.sql$/i.test(normalized) || /(^|\/)migrations?\//.test(normalized)) {
    category = 'sql-migration';
  } else if (/(^|\/)(charts|helm|templates)\//.test(normalized) || /\.(ya?ml)$/i.test(normalized) && /kube|deploy|helm|charts/.test(normalized)) {
    category = 'helm-kubernetes';
  } else if (/\.github\/workflows\//.test(normalized)) {
    category = 'github-actions';
  } else if (/mcp|schema|openapi|swagger/.test(normalized) && /\.(json|ya?ml|ts|js)$/i.test(normalized)) {
    category = 'mcp-schema';
  } else if (/(config|registry|manifest|catalog)/.test(normalized)) {
    category = 'configuration-registry';
  } else if (/(^|\/)(dist|build|generated|artifacts?)\//.test(normalized)) {
    category = 'generated-artifact';
  } else if (/\.(md|mdx|rst|txt)$/i.test(normalized)) {
    category = 'documentation';
  }

  return {
    path: filePath,
    category,
    classification: protectedSemantics ? 'SECURITY_OWNER_REVIEW' : 'MECHANICAL_REVIEW',
    automaticResolution: false,
    reviewRequired: true,
  };
}

export function orderPullRequestDependencies(
  pullRequests: Array<{ number: number; body: string | null }>,
): { sequence: number[]; dependencies: Record<number, number[]>; cycles: number[][] } {
  const byNumber = new Map(pullRequests.map((pr) => [pr.number, pr]));
  const dependencies: Record<number, number[]> = {};
  const dependencyPattern = /^\s*(?:depends-on|blocked-by):\s*(?:#|[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+#)(\d+)\s*$/gim;

  for (const pr of pullRequests) {
    const body = pr.body ?? '';
    const refs = new Set<number>();
    for (const match of body.matchAll(dependencyPattern)) {
      const number = Number(match[1]);
      if (number !== pr.number && byNumber.has(number)) refs.add(number);
    }
    dependencies[pr.number] = [...refs].sort((a, b) => a - b);
  }

  const visiting = new Set<number>();
  const visited = new Set<number>();
  const stack: number[] = [];
  const sequence: number[] = [];
  const cycles: number[][] = [];

  const visit = (number: number): void => {
    if (visited.has(number)) return;
    if (visiting.has(number)) {
      const start = stack.indexOf(number);
      cycles.push([...stack.slice(start), number]);
      return;
    }
    visiting.add(number);
    stack.push(number);
    for (const dependency of dependencies[number] ?? []) visit(dependency);
    stack.pop();
    visiting.delete(number);
    visited.add(number);
    sequence.push(number);
  };

  for (const pr of pullRequests) visit(pr.number);
  return { sequence, dependencies, cycles };
}

export async function inspectMergeInRepository(
  repositoryPath: string,
  sourceSha: string,
  targetSha: string,
  git: GitRunner = defaultGitRunner,
): Promise<{
  commonAncestorSha: string;
  sourceCommitsAhead: number;
  targetCommitsAhead: number;
  sourceChangedPaths: string[];
  targetChangedPaths: string[];
  conflicts: ClassifiedConflict[];
  mergeable: boolean;
}> {
  if (!SHA_PATTERN.test(sourceSha) || !SHA_PATTERN.test(targetSha)) {
    throw new Error('Source and target must be full 40-character commit SHAs');
  }

  const commonAncestorSha = assertSuccess(
    await git(repositoryPath, ['merge-base', sourceSha, targetSha]),
    'common ancestor discovery',
  );
  const [sourceAhead, targetAhead, sourceDiff, targetDiff] = await Promise.all([
    git(repositoryPath, ['rev-list', '--count', `${commonAncestorSha}..${sourceSha}`]),
    git(repositoryPath, ['rev-list', '--count', `${commonAncestorSha}..${targetSha}`]),
    git(repositoryPath, ['diff', '--name-only', '-z', commonAncestorSha, sourceSha]),
    git(repositoryPath, ['diff', '--name-only', '-z', commonAncestorSha, targetSha]),
  ]);
  const sourceCommitsAhead = Number(assertSuccess(sourceAhead, 'source divergence count'));
  const targetCommitsAhead = Number(assertSuccess(targetAhead, 'target divergence count'));
  if (!Number.isSafeInteger(sourceCommitsAhead) || !Number.isSafeInteger(targetCommitsAhead)) {
    throw new Error('Git returned an invalid divergence count');
  }

  const worktreePath = await mkdtemp(join(tmpdir(), 'korenet-git-reconcile-worktree-'));
  let mergeResult: GitResult;
  let conflictPaths: string[] = [];
  let worktreeCreated = false;
  let cleanupFailure: unknown;
  try {
    assertSuccess(await git(repositoryPath, ['worktree', 'add', '--detach', worktreePath, targetSha]), 'isolated worktree creation');
    worktreeCreated = true;
    mergeResult = await git(worktreePath, ['merge', '--no-commit', '--no-ff', '--no-edit', sourceSha]);
    if (mergeResult.code !== 0) {
      const unmerged = await git(worktreePath, ['diff', '--name-only', '--diff-filter=U', '-z']);
      if (unmerged.code !== 0) throw new Error('Unable to inventory unresolved Git merge paths');
      conflictPaths = parseNulSeparatedPaths(unmerged.stdout);
      if (conflictPaths.length === 0) {
        const detail = (mergeResult.stderr || mergeResult.stdout).trim().slice(-800);
        throw new Error(`Git merge analysis failed without a conflict inventory${detail ? `: ${detail}` : ''}`);
      }
    }
  } finally {
    if (worktreeCreated) {
      try {
        const removed = await git(repositoryPath, ['worktree', 'remove', '--force', worktreePath]);
        if (removed.code !== 0) cleanupFailure = new Error('Git worktree removal failed');
      } catch (error: unknown) {
        cleanupFailure = error;
      }
    }
    try {
      await rm(worktreePath, { recursive: true, force: true });
    } catch (error: unknown) {
      cleanupFailure ??= error;
    }
    try {
      const prune = await git(repositoryPath, ['worktree', 'prune']);
      if (prune.code !== 0) cleanupFailure ??= new Error('Git worktree metadata cleanup failed');
    } catch (error: unknown) {
      cleanupFailure ??= error;
    }
  }
  if (cleanupFailure) throw new Error('Ephemeral Git worktree cleanup failed; operator inspection is required');

  const conflicts = conflictPaths.map(classifyConflictPath);
  return {
    commonAncestorSha,
    sourceCommitsAhead,
    targetCommitsAhead,
    sourceChangedPaths: sourceDiff.stdout.split('\0').filter(Boolean),
    targetChangedPaths: targetDiff.stdout.split('\0').filter(Boolean),
    conflicts,
    mergeable: conflicts.length === 0,
  };
}

function parseConfiguredRepositories(raw: string | undefined): string[] {
  if (!raw?.trim()) return [];
  const repositories = [...new Set(raw.split(',').map((entry) => entry.trim()).filter(Boolean))];
  if (repositories.some((repo) => !REPO_PATTERN.test(repo))) {
    throw new Error('GIT_RECONCILE_ALLOWED_REPOSITORIES contains an invalid owner/repo value');
  }
  if (repositories.length > MAX_ESTATE_REPOSITORIES) {
    throw new Error(`GIT_RECONCILE_ALLOWED_REPOSITORIES exceeds the ${MAX_ESTATE_REPOSITORIES}-repository limit`);
  }
  return repositories;
}

function splitRepository(repo: string): { owner: string; repo: string } {
  const [owner, name] = repo.split('/');
  if (!owner || !name) throw new Error('Repository must use owner/repo form');
  return { owner, repo: name };
}

function parseNulSeparatedPaths(value: string): string[] {
  return value.split('\0').filter(Boolean);
}

export class GitReconciliationService {
  private readonly allowedRepositories: string[];

  constructor(
    private readonly github: Octokit,
    private readonly installationId: string | undefined,
    allowedRepositories: string | undefined = process.env['GIT_RECONCILE_ALLOWED_REPOSITORIES'],
    private readonly git: GitRunner = defaultGitRunner,
  ) {
    this.allowedRepositories = parseConfiguredRepositories(allowedRepositories);
  }

  private async authorizeRepository(repo: string): Promise<{ owner: string; repo: string }> {
    if (!this.allowedRepositories.includes(repo)) {
      throw new Error(`Repository ${repo} is not in the explicit Git reconciliation allowlist`);
    }
    const parsed = splitRepository(repo);
    await this.github.repos.get(parsed);
    return parsed;
  }

  private async getBranchSha(repo: { owner: string; repo: string }, branch: string): Promise<string> {
    const { data } = await this.github.repos.getBranch({ ...repo, branch });
    const sha = data.commit.sha;
    if (!SHA_PATTERN.test(sha)) throw new Error(`GitHub returned an invalid commit SHA for ${branch}`);
    return sha.toLowerCase();
  }

  private async withBareRepository<T>(
    repoName: string,
    branches: Array<{ branch: string; sha: string }>,
    operation: (barePath: string) => Promise<T>,
  ): Promise<T> {
    if (!this.installationId || !/^\d+$/.test(this.installationId)) {
      throw new Error('Git reconciliation requires a configured GitHub App installation identity');
    }
    const authentication = await this.github.auth({ type: 'installation', installationId: Number(this.installationId) });
    const token = z.object({ token: z.string().min(1) }).parse(authentication).token;
    const barePath = await mkdtemp(join(tmpdir(), 'korenet-git-reconcile-'));
    const header = `AUTHORIZATION: basic ${Buffer.from(`x-access-token:${token}`).toString('base64')}`;
    const gitEnv: NodeJS.ProcessEnv = {
      GIT_CONFIG_COUNT: '1',
      GIT_CONFIG_KEY_0: 'http.https://github.com/.extraheader',
      GIT_CONFIG_VALUE_0: header,
      GIT_CONFIG_GLOBAL: process.platform === 'win32' ? 'NUL' : '/dev/null',
    };
    try {
      assertSuccess(await this.git(barePath, ['init', '--bare'], gitEnv), 'temporary repository initialization');
      assertSuccess(
        await this.git(barePath, ['remote', 'add', 'origin', `https://github.com/${repoName}.git`], gitEnv),
        'temporary remote configuration',
      );
      for (const { branch, sha } of branches) {
        const refspec = `+refs/heads/${branch}:refs/remotes/origin/${branch}`;
        assertSuccess(
          await this.git(barePath, ['fetch', '--no-tags', '--no-recurse-submodules', '--filter=blob:none', 'origin', refspec], gitEnv),
          `fetch of pinned branch ${branch}`,
        );
        const fetchedSha = assertSuccess(
          await this.git(barePath, ['rev-parse', '--verify', `refs/remotes/origin/${branch}^{commit}`], gitEnv),
          `verification of branch ${branch}`,
        ).toLowerCase();
        if (fetchedSha !== sha.toLowerCase()) {
          throw new Error(`Branch ${branch} moved while being fetched; expected ${sha}, observed ${fetchedSha}`);
        }
      }
      return await operation(barePath);
    } finally {
      await rm(barePath, { recursive: true, force: false });
    }
  }

  async reconcilePlan(input: z.infer<typeof reconcileRequestSchema>) {
    const repository = await this.authorizeRepository(input.repo);
    const sourceSha = await this.getBranchSha(repository, input.sourceBranch);
    const targetSha = await this.getBranchSha(repository, input.targetBranch);
    if (sourceSha !== input.sourceSha.toLowerCase()) throw new Error('Stale source SHA: branch head differs from the requested pin');
    if (targetSha !== input.targetSha.toLowerCase()) throw new Error('Stale target SHA: branch head differs from the requested pin');

    const merge = await this.withBareRepository(input.repo, [
      { branch: input.sourceBranch, sha: sourceSha },
      { branch: input.targetBranch, sha: targetSha },
    ], async (barePath) => inspectMergeInRepository(barePath, sourceSha, targetSha, this.git));

    const [currentSource, currentTarget] = await Promise.all([
      this.getBranchSha(repository, input.sourceBranch),
      this.getBranchSha(repository, input.targetBranch),
    ]);
    if (currentSource !== sourceSha || currentTarget !== targetSha) {
      throw new Error('Concurrent branch modification detected during reconciliation analysis');
    }
    return {
      repository: input.repo,
      sourceBranch: input.sourceBranch,
      targetBranch: input.targetBranch,
      sourceSha,
      targetSha,
      ...merge,
      status: merge.mergeable ? 'PREVIEW_CLEAN' : 'BLOCKED_CONFLICTS',
      historiesPreserved: true,
      executionPerformed: false,
    };
  }

  async repositoryStatus(input: z.infer<typeof repoRequestSchema>) {
    const repository = await this.authorizeRepository(input.repo);
    const { data } = await this.github.repos.get(repository);
    const targetBranch = data.default_branch;
    const targetSha = await this.getBranchSha(repository, targetBranch);
    const { data: pulls } = await this.github.pulls.list({ ...repository, state: 'open', per_page: 100 });
    const pullStatuses = await Promise.all(pulls.map(async (pr) => {
      const { data: currentPull } = await this.github.pulls.get({
        ...repository,
        pull_number: pr.number,
      });
      const headSha = currentPull.head.sha.toLowerCase();
      const baseSha = currentPull.base.sha.toLowerCase();
      const compare = await this.github.repos.compareCommitsWithBasehead({
        ...repository,
        basehead: `${currentPull.base.sha}...${currentPull.head.sha}`,
      });
      return {
        pullNumber: currentPull.number,
        headSha,
        baseSha,
        headBranch: pr.head.ref,
        baseBranch: pr.base.ref,
        aheadBy: compare.data.ahead_by,
        behindBy: compare.data.behind_by,
        mergeable: currentPull.mergeable,
        mergeableState: currentPull.mergeable_state,
      };
    }));
    return {
      repository: input.repo,
      defaultBranch: targetBranch,
      defaultBranchSha: targetSha,
      status: 'READ_ONLY_SNAPSHOT',
      openPullRequestsMayBeTruncated: pulls.length === 100,
      openPullRequests: pullStatuses,
      observedAt: new Date().toISOString(),
    };
  }

  async pullRequestDependencies(input: z.infer<typeof repoRequestSchema>) {
    const repository = await this.authorizeRepository(input.repo);
    const pulls: Array<{ number: number; body: string | null }> = [];
    for (let page = 1; page <= 10; page += 1) {
      const { data } = await this.github.pulls.list({ ...repository, state: 'open', per_page: 100, page });
      pulls.push(...data.map((pr) => ({ number: pr.number, body: pr.body })));
      if (data.length < 100) break;
    }
    const graph = orderPullRequestDependencies(pulls.map((pr) => ({
      number: pr.number,
      body: pr.body,
    })));
    return {
      repository: input.repo,
      openPullRequests: pulls.length,
      dependencyGraph: graph.dependencies,
      recommendedSequence: graph.sequence,
      cycles: graph.cycles,
      complete: pulls.length < 1_000,
      source: 'explicit Depends-On / Blocked-By body lines',
    };
  }

  async inspectEstate() {
    const repositories = await Promise.all(this.allowedRepositories.map(async (fullName) => {
      const repo = await this.authorizeRepository(fullName);
      const { data } = await this.github.repos.get(repo);
      const { data: pulls } = await this.github.pulls.list({ ...repo, state: 'open', per_page: 100 });
      return {
        repository: data.full_name,
        private: data.private,
        archived: data.archived,
        defaultBranch: data.default_branch,
        openPullRequests: pulls.length,
        pullRequestCountMayBeTruncated: pulls.length === 100,
      };
    }));
    return {
      repositories,
      allowlistSize: this.allowedRepositories.length,
      readOnly: true,
      complete: this.allowedRepositories.length > 0 && repositories.length === this.allowedRepositories.length,
    };
  }

  async pullRequestReadiness(input: z.infer<typeof prRequestSchema>) {
    const repository = await this.authorizeRepository(input.repo);
    const { data: pr } = await this.github.pulls.get({ ...repository, pull_number: input.pullNumber });
    const headSha = pr.head.sha.toLowerCase();
    if (!SHA_PATTERN.test(headSha)) throw new Error('GitHub returned an invalid pull-request head SHA');
    const checksResponse = await this.github.checks.listForRef({
      ...repository,
      ref: headSha,
      per_page: 100,
    });
    const reviewsResponse = await this.github.pulls.listReviews({
      ...repository,
      pull_number: input.pullNumber,
      per_page: 100,
    });

    let branchProtection: Awaited<ReturnType<Octokit['repos']['getBranchProtection']>>['data'] | null = null;
    let branchProtectionError: string | null = null;
    try {
      const protection = await this.github.repos.getBranchProtection({ ...repository, branch: pr.base.ref });
      branchProtection = protection.data;
    } catch (error: unknown) {
      const status = (error as { status?: number }).status;
      if (status !== 404) {
        throw new Error(`Branch-protection policy lookup failed${status ? ` with HTTP ${status}` : ''}`);
      }
      branchProtectionError = 'Branch protection is not configured or not visible to this installation';
    }

    const requiredContexts = branchProtection?.required_status_checks?.contexts ?? [];
    const requiredChecks = branchProtection?.required_status_checks?.checks?.map((check) => check.context) ?? [];
    const requiredNames = [...new Set([...requiredContexts, ...requiredChecks])];
    const checks = checksResponse.data.check_runs.map((check) => ({
      name: check.name,
      headSha: check.head_sha,
      status: check.status,
      conclusion: check.conclusion,
      exactHead: check.head_sha.toLowerCase() === headSha,
    }));
    const requiredCheckResults = requiredNames.map((name) => {
      const found = checks.filter((check) => check.name === name && check.exactHead);
      return { name, passed: found.length > 0 && found.every((check) => check.status === 'completed' && check.conclusion === 'success') };
    });
    const approvalCountRequired = branchProtection?.required_pull_request_reviews?.required_approving_review_count ?? null;
    const latestReviews = new Map<string, (typeof reviewsResponse.data)[number]>();
    for (const review of reviewsResponse.data) {
      if (!review.user?.login || review.commit_id?.toLowerCase() !== headSha || !review.submitted_at) continue;
      const existing = latestReviews.get(review.user.login);
      if (!existing?.submitted_at || review.submitted_at > existing.submitted_at) latestReviews.set(review.user.login, review);
    }
    const approvedReviewers = [...latestReviews.values()].filter((review) => review.state === 'APPROVED').map((review) => review.user!.login);
    const reviewersPass = approvalCountRequired !== null && approvedReviewers.length >= approvalCountRequired;
    const { data: latestPr } = await this.github.pulls.get({ ...repository, pull_number: input.pullNumber });
    const currentHeadSha = latestPr.head.sha.toLowerCase();
    const currentBaseSha = latestPr.base.sha.toLowerCase();
    const unresolved = [
      ...(pr.state !== 'open' ? ['pull request is not open'] : []),
      ...(pr.draft ? ['pull request is draft'] : []),
      ...(pr.mergeable !== true || pr.mergeable_state !== 'clean' ? ['GitHub has not reported clean mergeability'] : []),
      ...(currentHeadSha !== headSha ? ['pull-request head changed during readiness evaluation'] : []),
      ...(currentBaseSha !== pr.base.sha.toLowerCase() ? ['pull-request base changed during readiness evaluation'] : []),
      ...(latestPr.state !== 'open' ? ['pull request is no longer open'] : []),
      ...(latestPr.draft ? ['pull request became a draft during readiness evaluation'] : []),
      ...(latestPr.mergeable !== true || latestPr.mergeable_state !== 'clean' ? ['latest pull-request state is not cleanly mergeable'] : []),
      ...(branchProtection === null ? [branchProtectionError ?? 'branch protection is unverified'] : []),
      ...requiredCheckResults.filter((item) => !item.passed).map((item) => `required exact-head check is not successful: ${item.name}`),
      ...(requiredNames.length === 0 ? ['no required status checks are configured or visible'] : []),
      ...(approvalCountRequired === null ? ['required review count is not configured or visible'] : []),
      ...(!reviewersPass ? ['required approvals for the current exact head are not verified'] : []),
    ];
    return {
      repository: input.repo,
      pullNumber: pr.number,
      state: pr.state,
      draft: pr.draft,
      headSha,
      currentHeadSha,
      baseSha: pr.base.sha.toLowerCase(),
      currentBaseSha,
      mergeable: latestPr.mergeable,
      mergeableState: latestPr.mergeable_state,
      checks,
      requiredChecks: requiredCheckResults,
      approvedReviewers,
      approvalCountRequired,
      branchProtectionVerified: branchProtection !== null,
      ready: unresolved.length === 0,
      status: unresolved.length === 0 ? 'READY' : 'NOT_READY',
      blockers: unresolved,
    };
  }
}
