const fs = require('node:fs');
const path = require('node:path');
const cp = require('node:child_process');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const root = process.cwd();
const statePath = path.join(root, '.tmp/koreops-publication-state.json');
const state = JSON.parse(fs.readFileSync(statePath, 'utf8'));
const cleanEnv = { ...process.env }; delete cleanEnv.GIT_INDEX_FILE;
const git = (args, options = {}) => cp.execFileSync('git', args, { cwd: root, env: cleanEnv, maxBuffer: 32 * 1024 * 1024, ...options });
const text = args => git(args).toString('utf8').trim();
assert.equal(text(['rev-parse', 'HEAD']), state.originalHead);
const realIndex = path.resolve(root, text(['rev-parse', '--git-path', 'index']));
state.indexHash = crypto.createHash('sha256').update(fs.readFileSync(realIndex)).digest('hex');
const temporaryIndex = path.join(state.stage, 'publication.index');
const env = { ...cleanEnv, GIT_INDEX_FILE: temporaryIndex };
const stageGit = args => git(args, { env });
stageGit(['read-tree', state.base]);
state.files = [...new Set(state.files)].filter(file => file !== 'Tools/mcp-koreops-server/package-lock.json');
for (const file of state.files) {
  const source = path.join(state.stage, file);
  assert(fs.statSync(source).isFile(), file);
  let contents = fs.readFileSync(source);
  let lineEnding = '\n';
  const entry = text(['ls-tree', state.base, '--', file]);
  let mode = '100644';
  if (entry) {
    mode = entry.split(' ')[0];
    const before = git(['show', `${state.base}:${file}`]);
    lineEnding = before.includes(Buffer.from('\r\n')) ? '\r\n' : '\n';
  }
  assert(!contents.includes(0), `Unexpected binary file: ${file}`);
  contents = Buffer.from(contents.toString('utf8').replace(/\r\n/g, '\n').replace(/\n/g, lineEnding));
  const hash = git(['hash-object', '-w', '--no-filters', '--stdin'], { input: contents }).toString('utf8').trim();
  stageGit(['update-index', '--add', '--cacheinfo', `${mode},${hash},${file}`]);
}
state.tree = stageGit(['write-tree']).toString('utf8').trim();
state.changed = text(['diff', '--name-only', state.base, state.tree]).split('\n');
assert(state.changed.every(file => state.files.includes(file)));
assert(state.changed.length >= 30 && state.changed.length <= 50);
git(['diff', '--check', state.base, state.tree]);
assert.equal(crypto.createHash('sha256').update(fs.readFileSync(realIndex)).digest('hex'), state.indexHash);
fs.writeFileSync(statePath, JSON.stringify(state, null, 2));
console.log(git(['diff', '--stat', state.base, state.tree]).toString('utf8'));
console.log(JSON.stringify({ base: state.base, tree: state.tree, files: state.changed.length, sharedIndexUnchanged: true }));