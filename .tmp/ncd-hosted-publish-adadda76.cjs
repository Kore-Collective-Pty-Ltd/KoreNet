const fs = require('node:fs');
const cp = require('node:child_process');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');
const env = {...process.env};
delete env.GIT_INDEX_FILE;
const git = (...args) => cp.execFileSync('git', args, {env, maxBuffer: 32 * 1024 * 1024});
const base = '28337e5cc78484a1adc72f83a4423d8c8b36b2e4';
const directory = 'C:/Users/BRYANM~1/AppData/Local/Temp/ncd-hosted-AtX6my';
const files = ['.github/workflows/deploy-ncd-portal.yml', '.github/runner-posture-exemptions.yml'];
const branch = 'fix/ncd-approved-hosted-build-runner';
const head = git('rev-parse', 'HEAD');
const staged = git('ls-files', '--stage', '-z');
const normalize = text => text.replace(/\r\n/g, '\n');
const original = normalize(git('show', `${base}:${files[0]}`).toString());
const candidate = normalize(fs.readFileSync(path.join(directory, files[0]), 'utf8'));
assert.equal(candidate, original.replace('runs-on: self-hosted', 'runs-on: ubuntu-24.04'));
const index = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'ncd-hosted-index-')), 'index');
const isolated = (...args) => cp.execFileSync('git', args, {env: {...env, GIT_INDEX_FILE: index}});
isolated('read-tree', base);
for (const file of files) {
  const parent = git('show', `${base}:${file}`);
  let text = normalize(fs.readFileSync(path.join(directory, file), 'utf8'));
  if (parent.includes(Buffer.from('\r\n'))) text = text.replace(/\n/g, '\r\n');
  const blob = cp.execFileSync('git', ['hash-object', '-w', '--no-filters', '--stdin'], {env, input:text}).toString().trim();
  isolated('update-index', '--add', '--cacheinfo', `100644,${blob},${file}`);
}
const tree = isolated('write-tree').toString().trim();
assert.deepEqual(git('diff','--name-only',base,tree).toString().trim().split(/\r?\n/).sort(), files.sort());
git('-c','core.whitespace=cr-at-eol','diff','--check',base,tree);
console.log(git('diff','--stat',base,tree).toString());
if (process.argv.includes('--publish')) {
  assert.equal(git('ls-remote','origin',`refs/heads/${branch}`).toString().trim(),'');
  const commit = cp.execFileSync('git',['commit-tree',tree,'-p',base],{env,input:'fix(ncd): use operator-approved hosted build runner\n\nScope exception to NCD build-only on ubuntu-24.04. Preserve source binding, human build confirmation, OIDC, production environment and deployment separation. Full runner-posture scan passed.\n'}).toString().trim();
  git('push','origin',`${commit}:refs/heads/${branch}`);
  assert.equal(git('ls-remote','origin',`refs/heads/${branch}`).toString().trim().split(/\s+/)[0],commit);
  assert.deepEqual(git('rev-parse','HEAD'),head);
  assert.deepEqual(git('ls-files','--stage','-z'),staged);
  console.log(JSON.stringify({commit,tree,branch,sharedHeadAndIndexPreserved:true}));
}