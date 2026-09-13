const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const repo = path.resolve(__dirname, '..');
const env = { ...process.env };
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, { cwd: repo, env, maxBuffer: 128 * 1024 * 1024 });
const base = '14a9680e2beab4ea259eea78e82e280b767bf9d3';
const branch = 'fix/ncd-save-mapping-build-only';
const files = ['CoreBanking.Connectors.Module/Services/ConnectorObApiGatewayService.cs',
  'KORS.GoLive.Module.Tests/CoreBankingConnectorRegistrationTests.cs', 'services/ncd-portal/SAVE_REMEDIATION.md'];
const head = git('rev-parse', 'HEAD');
const staged = git('ls-files', '--stage', '-z');
assert.equal(git('ls-remote', 'origin', `refs/heads/${branch}`).toString().trim().split(/\s+/)[0], base);
for (const file of files.slice(0, 2)) assert.deepEqual(git('show', `HEAD:${file}`), git('show', `${base}:${file}`));
const snapshot = fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-remaining-'));
const sources = ['CoreBanking.Connectors.Module', 'KORS.GoLive.Module.Tests', 'KORS.GoLive.Module',
  'GBA.Module', 'Common.Fabric', 'Fabric.Data/Protos', 'MessagingRail.Adapters.Module', 'KoreNet.Common', 'src/KoreNet.Messaging'];
const root = git('ls-tree', '--name-only', base).toString().trim().split(/\r?\n/);
sources.push(...root.filter(name => /^(Directory\..*\.(props|targets)|global\.json|[Nn]u[Gg]et\.[Cc]onfig)$/.test(name)));
const archive = path.join(snapshot, 'source.tar');
fs.writeFileSync(archive, git('archive', base, ...sources));
cp.execFileSync('tar', ['-xf', archive, '-C', snapshot]);
const entries = files.map(file => {
  const target = path.join(snapshot, file);
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.copyFileSync(path.join(repo, file), target);
  return { path: file, sourceSha256: crypto.createHash('sha256').update(fs.readFileSync(target)).digest('hex') };
});
assert.deepEqual(git('rev-parse', 'HEAD'), head);
assert.deepEqual(git('ls-files', '--stage', '-z'), staged);
const result = { base, branch, snapshot, entries };
fs.writeFileSync(path.join(repo, '.tmp/ncd-remaining.json'), JSON.stringify(result, null, 2) + '\n');
console.log(JSON.stringify(result));