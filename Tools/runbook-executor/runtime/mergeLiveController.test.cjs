'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const { mergeController, parse, collect, RECOVERED } = require('./mergeLiveController.cjs');

const livePath = process.env.EXECUTOR_LIVE_CONTROLLER_FIXTURE;
if (!livePath) throw new Error('EXECUTOR_LIVE_CONTROLLER_FIXTURE must identify the pinned live controller');
const liveText = fs.readFileSync(livePath, 'utf8');
const repositoryPath = path.join(__dirname, '..', 'src', 'index.ts');
const repositoryText = fs.readFileSync(repositoryPath, 'utf8');

test('rejects an unreviewed live digest before generating a merged controller', () => {
  assert.throws(() => mergeController(liveText + '\n', repositoryText), /pinned digest/);
});

test('recovers exactly the four live-only runbooks and retains both dispatcher sets', () => {
  const result = mergeController(liveText, repositoryText);
  const before = collect(parse(liveText, 'live.js'));
  const current = collect(parse(repositoryText, 'index.ts'));
  const after = collect(parse(result.source, 'merged.ts'));
  assert.equal(result.manifest.recoveredRunbooks.length, 4);
  for (const name of new Set([...before.branches.keys(), ...current.branches.keys()])) {
    assert.ok(after.branches.has(name), name);
  }
  for (const name of RECOVERED) {
    assert.ok(after.registrations.has(name), name);
  }
  assert.ok(result.source.includes('verifyApprovalEnvelope'));
  assert.ok(result.source.includes('checkPnrPreflight'));
  assert.ok(result.source.includes('executor-persistence.mssql.sql'));
  assert.ok(result.source.includes('createExecutorReadiness'));
  assert.ok(!result.source.includes("require('pg')"));
});

test('preserves recovered registration policy expressions and branch bodies', () => {
  const result = mergeController(liveText, repositoryText);
  const beforeSource = parse(liveText, 'live.js');
  const afterSource = parse(result.source, 'merged.ts');
  const before = collect(beforeSource);
  const after = collect(afterSource);
  const normalize = text => text.replaceAll('node_path_1.default', 'path').replace(/\s+/g, '');
  for (const name of RECOVERED) {
    assert.equal(normalize(before.registrations.get(name).getText(beforeSource)),
      normalize(after.registrations.get(name).getText(afterSource)));
    assert.equal(normalize(before.branches.get(name).thenStatement.getText(beforeSource)),
      normalize(after.branches.get(name).thenStatement.getText(afterSource)));
  }
});

test('does not rewrite existing source expressions outside the explicit insertions', () => {
  const result = mergeController(liveText, repositoryText);
  const currentSource = parse(repositoryText, 'index.ts');
  const afterSource = parse(result.source, 'merged.ts');
  const current = collect(currentSource);
  const after = collect(afterSource);
  for (const [name, node] of current.registrations) {
    assert.equal(after.registrations.get(name).getText(afterSource), node.getText(currentSource), name);
  }
});

test('generated source is syntactically valid and deterministic', () => {
  const first = mergeController(liveText, repositoryText);
  const second = mergeController(liveText, repositoryText);
  assert.deepEqual(first, second);
  const emitted = ts.transpileModule(first.source, {
    fileName: 'index.ts',
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
    reportDiagnostics: true,
  });
  assert.equal((emitted.diagnostics ?? []).filter(d => d.category === ts.DiagnosticCategory.Error).length, 0);
  new (require('node:vm').Script)(emitted.outputText);
});

test('rejects double recovery instead of duplicating or overriding a repository handler', () => {
  const result = mergeController(liveText, repositoryText);
  assert.throws(() => mergeController(liveText, result.source), /overwrite/);
});
