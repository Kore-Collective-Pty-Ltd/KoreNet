const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');

const target = 'FNB_R1_BINDING_RBAC_APPLY_RUNBOOK_ID';
const anchor = 'KOREPULSE_RBAC_APPLY_RUNBOOK_ID';
const hash = value => crypto.createHash('sha256').update(value).digest('hex');

function parse(text) {
  const file = ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
  assert.equal(file.parseDiagnostics.length, 0, 'Entrypoint must parse before patching');
  return file;
}

function unique(file, predicate) {
  const matches = [];
  function visit(node) {
    if (predicate(node)) matches.push(node);
    ts.forEachChild(node, visit);
  }
  visit(file);
  assert.equal(matches.length, 1, 'Expected exactly one AST insertion anchor');
  return matches[0];
}

function constant(file, name) {
  return unique(file, node => ts.isVariableStatement(node)
    && node.declarationList.declarations.some(declaration => declaration.name.getText(file) === name));
}

function registration(file, name) {
  return unique(file, node => ts.isObjectLiteralExpression(node)
    && node.properties.some(property => ts.isPropertyAssignment(property)
      && property.name.getText(file) === 'registered' && property.initializer.kind === ts.SyntaxKind.TrueKeyword)
    && node.properties.some(property => ts.isPropertyAssignment(property)
      && property.name.getText(file) === 'runbookId' && property.initializer.getText(file) === name));
}

function branch(file, name) {
  return unique(file, node => ts.isIfStatement(node) && ts.isBinaryExpression(node.expression)
    && node.expression.left.getText(file) === 'runbookId'
    && node.expression.operatorToken.kind === ts.SyntaxKind.EqualsEqualsEqualsToken
    && node.expression.right.getText(file) === name);
}

function preserve(baselineText, mergedText) {
  assert.ok(!baselineText.includes(target), 'Installer already present; do not duplicate');
  const baseline = parse(baselineText);
  const merged = parse(mergedText);
  const sourceConstant = constant(merged, target).getText(merged);
  const sourceRegistration = registration(merged, target).getText(merged);
  const sourceBranch = branch(merged, target);
  const branchText = `if (${sourceBranch.expression.getText(merged)}) ${sourceBranch.thenStatement.getText(merged)} else `;
  for (const dependency of ['dispatchSimplePythonRunbookAsync', 'publishAuditEvent', 'buildRunbookExecutionMessage']) {
    unique(baseline, node => ts.isFunctionDeclaration(node) && node.name?.text === dependency);
  }
  const baselineZod = unique(baseline, node => ts.isVariableDeclaration(node) && node.name.getText(baseline) === 'zod_1');
  const mergedZod = unique(merged, node => ts.isVariableDeclaration(node) && node.name.getText(merged) === 'zod_1');
  assert.equal(baselineZod.initializer.getText(baseline), mergedZod.initializer.getText(merged));
  const additions = [
    { offset: constant(baseline, anchor).end, text: `\n${sourceConstant}` },
    { offset: registration(baseline, anchor).getStart(baseline), text: `${sourceRegistration},\n    ` },
    { offset: branch(baseline, anchor).getStart(baseline), text: branchText },
  ].sort((left, right) => right.offset - left.offset);
  let candidate = baselineText;
  for (const addition of additions) {
    assert.ok(!candidate.includes(addition.text), 'Addition already exists');
    candidate = candidate.slice(0, addition.offset) + addition.text + candidate.slice(addition.offset);
  }
  const result = parse(candidate);
  constant(result, target);
  registration(result, target);
  branch(result, target);
  let restored = candidate;
  for (const addition of additions) {
    assert.equal(restored.split(addition.text).length, 2, 'Addition must be uniquely reversible');
    restored = restored.replace(addition.text, '');
  }
  assert.equal(restored, baselineText, 'Patch changed baseline bytes outside approved additions');
  return { candidate, evidence: { baselineSha256: hash(baselineText), mergedSha256: hash(mergedText),
    candidateSha256: hash(candidate), reversalSha256: hash(restored), additions: additions.length,
    baselinePreserved: true, sourceMapRegenerated: false } };
}

module.exports = { preserve };

if (require.main === module) {
  const directory = process.argv[2];
  assert.ok(directory, 'Build directory required');
  const baseline = fs.readFileSync(path.join(directory, 'baseline.js'), 'utf8');
  const merged = fs.readFileSync(path.join(directory, 'merged.js'), 'utf8');
  const result = preserve(baseline, merged);
  fs.writeFileSync(path.join(directory, 'index.js'), result.candidate, { flag: 'wx' });
  fs.writeFileSync(path.join(directory, 'preservation.json'), JSON.stringify(result.evidence, null, 2), { flag: 'wx' });
  process.stdout.write(`${JSON.stringify(result.evidence)}\n`);
}