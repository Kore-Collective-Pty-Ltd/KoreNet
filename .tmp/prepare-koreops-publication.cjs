const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const root = process.cwd();
const git = (args, options = {}) => cp.execFileSync('git', args, { cwd: root, maxBuffer: 32 * 1024 * 1024, ...options });
const text = args => git(args).toString('utf8').trim();
const base = text(['rev-parse', 'origin/main']);
const stage = fs.mkdtempSync(path.join(os.tmpdir(), 'koreops-publication-'));
const ownedRoots = ['KoreOps.Module', 'KoreOps.Module.Tests', 'Tools/mcp-koreops-server', 'deploy/k8s/koreops-readonly'];
const individual = ['Tools/runbook-executor/src/koreopsCredentialRunbook.ts', 'Tools/runbook-executor/src/koreopsCredentialRunbook.test.ts',
  'Tools/runbook-executor/src/koreopsReadonlyRunbook.ts', 'Tools/runbook-executor/src/koreopsReadonlyRunbook.test.ts',
  'config/runbooks/RB-KOREOPS-CREDENTIAL-PROVISION-001.yaml', 'config/runbooks/RB-KOREOPS-READONLY-ROLLOUT-001.yaml',
  'docs/runbooks/koreops-postgres-lookup-repair.md'];
const changed = text(['ls-files', '-m', '-o', '--exclude-standard', '--', ...ownedRoots, ...individual]).split(/\r?\n/).filter(Boolean);
const files = [...new Set(changed)];
assert(files.length >= 30);
const archive = path.join(stage, 'base.tar');
git(['archive', '--format=tar', `--output=${archive}`, base, '--', 'Tools/runbook-executor', 'Tools/mcp-koreops-server',
  'KoreOps.Module', 'Common.Fabric', 'KoreNet.Common', 'src/KoreNet.Messaging', 'Fabric.Data/Protos',
  'Directory.Build.props', 'Directory.Build.targets', 'global.json', 'NuGet.Config',
  'Scripts/deploy/stage-runbook-executor-context.ps1', 'config/runbooks', 'deploy/k8s/mcp-readonly-fleet.yaml',
  'Infrastructure/helm/korenet-umbrella/charts/koreops']);
cp.execFileSync('tar', ['-xf', archive, '-C', stage]);
fs.unlinkSync(archive);
function write(file, content) { const target = path.join(stage, file); fs.mkdirSync(path.dirname(target), { recursive: true }); fs.writeFileSync(target, content); }
for (const file of files) write(file, fs.readFileSync(path.join(root, file)));
const shared = ['Tools/runbook-executor/src/index.ts', 'Tools/runbook-executor/Dockerfile', 'Tools/runbook-executor/Dockerfile.overlay',
  'Scripts/deploy/stage-runbook-executor-context.ps1', 'deploy/k8s/mcp-readonly-fleet.yaml', 'Tools/runbook-executor/package.json'];
const normalized = value => value.replace(/\r\n/g, '\n');
function replaceOnce(source, needle, replacement) { assert.equal(source.split(needle).length, 2, `unique anchor: ${needle.slice(0, 120)}`); return source.replace(needle, replacement); }
function baseText(file) { return normalized(git(['show', `${base}:${file}`]).toString('utf8')); }
function saveShared(file, content) {
  const original = git(['show', `${base}:${file}`]);
  const lineEnding = original.includes(Buffer.from('\r\n')) ? '\r\n' : '\n';
  write(file, content.replace(/\n/g, lineEnding));
}
const indexPath = shared[0];
const current = normalized(fs.readFileSync(path.join(root, indexPath), 'utf8'));
let index = baseText(indexPath);
const imports = current.split('\n').filter(line => /^import .*from '.\/koreops(?:Credential|Readonly)Runbook';$/.test(line));
assert.equal(imports.length, 2);
index = replaceOnce(index, "import { dispatchNcdSidecarRepairRunbook, NCD_SIDECAR_REPAIR_RUNBOOK_ID } from './ncdSidecarRepairRunbook';", "import { dispatchNcdSidecarRepairRunbook, NCD_SIDECAR_REPAIR_RUNBOOK_ID } from './ncdSidecarRepairRunbook';\n" + imports.join('\n'));
const start = current.indexOf('  {\n    runbookId: KOREOPS_CREDENTIAL_RUNBOOK_ID,');
const end = current.indexOf('  {\n    runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,', start);
assert(start > 0 && end > start);
index = replaceOnce(index, '  {\n    runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,', current.slice(start, end) + '  {\n    runbookId: NCD_SIDECAR_REPAIR_RUNBOOK_ID,');
const dispatchStart = current.indexOf('    } else if (runbookId === KOREOPS_CREDENTIAL_RUNBOOK_ID) {');
const dispatchEnd = current.indexOf('    } else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID) {', dispatchStart);
assert(dispatchStart > 0 && dispatchEnd > dispatchStart);
index = replaceOnce(index, '    } else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID) {', current.slice(dispatchStart, dispatchEnd) + '    } else if (runbookId === NCD_SIDECAR_REPAIR_RUNBOOK_ID) {');
saveShared(indexPath, index);
for (const file of shared.slice(1, 4)) {
  const additions = normalized(fs.readFileSync(path.join(root, file), 'utf8')).split('\n').filter(line => /^(COPY|Copy-RepoPath) .*RB-KOREOPS-(CREDENTIAL-PROVISION|READONLY-ROLLOUT)-001\.yaml/.test(line));
  assert.equal(additions.length, 2, file);
  let content = baseText(file);
  const anchor = content.split('\n').find(line => /^(COPY|Copy-RepoPath) ["']?config\/runbooks\//.test(line))
    ?? content.split('\n').find(line => /^COPY --from=builder \/app\/dist/.test(line));
  assert(anchor, file);
  content = replaceOnce(content, anchor, anchor + '\n' + additions.join('\n'));
  saveShared(file, content);
}
const fleetPath = shared[4];
const fleetCurrent = normalized(fs.readFileSync(path.join(root, fleetPath), 'utf8'));
const fleetBase = baseText(fleetPath);
const section = value => { const begin = value.indexOf('# ---- koreops ----'); const finish = value.indexOf('# ---- korerouter ----', begin); assert(begin >= 0 && finish > begin); return value.slice(begin, finish); };
saveShared(fleetPath, replaceOnce(fleetBase, section(fleetBase), section(fleetCurrent)));
const packagePath = shared[5];
let packageText = baseText(packagePath);
const packageObject = JSON.parse(packageText);
assert.equal(packageObject.devDependencies.yaml, undefined);
packageText = replaceOnce(packageText, '"typescript": "^5.5.3"', '"typescript": "^5.5.3",\n    "yaml": "^2.9.1"');
saveShared(packagePath, packageText);
files.push(...shared, 'Tools/runbook-executor/package-lock.json');
const receipt = { stage, base, files: [...new Set(files)], originalHead: text(['rev-parse', 'HEAD']),
  indexPath: text(['rev-parse', '--git-path', 'index']), sourceHashes: Object.fromEntries(changed.map(file => [file, text(['hash-object', '--no-filters', file])])) };
fs.writeFileSync(path.join(root, '.tmp/koreops-publication-state.json'), JSON.stringify(receipt, null, 2));
console.log(JSON.stringify({ stage, base, fileCount: receipt.files.length, sharedFiles: shared }, null, 2));