const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');

const repo = path.resolve(__dirname, '..');
const base = '18facb5bb97825ee2cb642c46d08706d3661d3fa';
const branch = 'fix/ncd-executor-connection-diagnostics-20260912';
const environment = { ...process.env };
delete environment.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env: environment, maxBuffer: 64 * 1024 * 1024 });
const headBefore = git('rev-parse', 'HEAD');
const stagedBefore = git('diff', '--cached', '--raw', '--no-abbrev');
const remote = git('ls-remote', 'origin', 'refs/heads/main').toString().trim().split(/\s+/)[0];
assert.equal(remote, base, 'Main changed; rebuild the candidate');
assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim(), '', 'Branch already exists');
const snapshot = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-pr-candidate-'));
const archive = path.join(snapshot, 'source.tar');
const sources = [
  'Tools/runbook-executor',
  'Scripts/deploy/stage-runbook-executor-context.ps1',
  'config/runbooks/rb-ncd-sidecar-port-repair-001.yaml',
  'config/runbooks/rb-ncd-portal-statefulset-rollout-001.yaml',
  'deploy/k8s/mcp-runbook-executor/rbac-omegafinal-product-fabric-consumers.yaml',
];
fs.writeFileSync(archive, cp.execFileSync('git', ['archive', base, ...sources], { cwd: repo, maxBuffer: 64 * 1024 * 1024 }));
cp.execFileSync('tar', ['-xf', archive, '-C', snapshot]);
const patch = path.join(repo, 'Receipts/ncd-executor-connection-diagnostics-18facb5b.patch');
cp.execFileSync('git', ['apply', '--check', patch], { cwd: snapshot });
cp.execFileSync('git', ['apply', patch], { cwd: snapshot });
const contracts = ['rb-ncd-sidecar-port-repair-001.yaml', 'rb-ncd-portal-statefulset-rollout-001.yaml'];
const dockerPath = path.join(snapshot, 'Tools/runbook-executor/Dockerfile');
let docker = fs.readFileSync(dockerPath, 'utf8');
const localDocker = fs.readFileSync(path.join(repo, 'Tools/runbook-executor/Dockerfile'), 'utf8');
const checks = localDocker.match(/RUN test -s dist\/index\.js[\s\S]*?(?=\r?\n\r?\nUSER mcpuser)/);
assert(checks, 'Image smoke checks missing');
const newline = docker.includes('\r\n') ? '\r\n' : '\n';
const payloadAnchor = /FROM scratch AS runtime-payload-3\r?\n(?:(?!FROM )[^\r\n]*\r?\n)*?WORKDIR \/payload/;
assert(payloadAnchor.test(docker), 'Runtime payload anchor missing');
docker = docker.replace(payloadAnchor, match => match + newline + contracts.map(name => `COPY config/runbooks/${name} ./config/runbooks/${name}`).join(newline));
docker = docker.replace('USER mcpuser', checks[0].replace(/\r?\n/g, newline) + newline + newline + 'USER mcpuser');
fs.writeFileSync(dockerPath, docker);
const stagePath = path.join(snapshot, 'Scripts/deploy/stage-runbook-executor-context.ps1');
let stage = fs.readFileSync(stagePath, 'utf8');
const stageNewline = stage.includes('\r\n') ? '\r\n' : '\n';
const anchor = 'Copy-RepoPath "Tools/runbook-executor/src" -Recurse';
assert(stage.includes(anchor));
stage = stage.replace(anchor, anchor + stageNewline + contracts.map(name => `Copy-RepoPath "config/runbooks/${name}"`).join(stageNewline));
fs.writeFileSync(stagePath, stage);
const executor = path.join(snapshot, 'Tools/runbook-executor');
fs.symlinkSync(path.join(repo, 'Tools/runbook-executor/node_modules'), path.join(executor, 'node_modules'), 'junction');
const run = args => {
  const result = cp.spawnSync(process.execPath, args, { cwd: executor, env: { ...environment, TS_NODE_PROJECT: path.join(executor, 'tsconfig.json') }, stdio: 'inherit' });
  assert.equal(result.status, 0, `Validation failed: ${args[0]}`);
};
run(['node_modules/jest/bin/jest.js', '--runInBand', '--runTestsByPath', 'src/ncdSidecarRepairRunbook.test.ts', 'src/ncdPortalRolloutRunbook.test.ts']);
run(['node_modules/typescript/bin/tsc', '--noEmit']);

const files = ['Tools/runbook-executor/src/ncdSidecarRepairRunbook.ts', 'Tools/runbook-executor/src/ncdSidecarRepairRunbook.test.ts', 'Tools/runbook-executor/src/index.ts', 'Tools/runbook-executor/Dockerfile', 'Scripts/deploy/stage-runbook-executor-context.ps1'];
const isolatedEnv = { ...environment, GIT_INDEX_FILE: path.join(snapshot, 'index') };
const isolatedGit = (...args) => cp.execFileSync('git', args, { cwd: repo, env: isolatedEnv });
isolatedGit('read-tree', base);
for (const file of files) {
  const blob = git('hash-object', '-w', '--no-filters', path.join(snapshot, file)).toString().trim();
  isolatedGit('update-index', '--add', '--cacheinfo', `100644,${blob},${file}`);
}
const tree = isolatedGit('write-tree').toString().trim();
const changed = git('diff', '--name-only', base, tree).toString().trim().split(/\r?\n/).sort();
assert.deepEqual(changed, [...files].sort());
console.log(git('diff', '--stat', base, tree).toString());
assert.deepEqual(git('rev-parse', 'HEAD'), headBefore);
assert.deepEqual(git('diff', '--cached', '--raw', '--no-abbrev'), stagedBefore);
const commit = cp.execFileSync('git', ['commit-tree', tree, '-p', base], {
  cwd: repo, env: environment,
  input: 'fix(ncd): support in-cluster repair and preserve safe diagnostics\n\nUse isolated service-account configuration in the executor namespace while retaining the named workstation context locally. Return sanitized repair failure codes through the existing audited dispatch. Preserve approval, PNR, scope and rollback gates.\n\nValidated on this exact main-based source snapshot: 43 focused tests and TypeScript typecheck. No runbook execution or deployment performed.\n',
}).toString().trim();
git('update-ref', `refs/heads/${branch}`, commit, '0'.repeat(40));
git('push', 'origin', `${commit}:refs/heads/${branch}`);
assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim().split(/\s+/)[0], commit);
assert.deepEqual(git('rev-parse', 'HEAD'), headBefore);
assert.deepEqual(git('diff', '--cached', '--raw', '--no-abbrev'), stagedBefore);
console.log(JSON.stringify({ branch, commit, base, snapshot, sharedHeadAndIndexPreserved: true, deployed: false }));