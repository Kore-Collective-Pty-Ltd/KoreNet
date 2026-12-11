const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');
const id = 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001';
const profiles = {
  backend: { id, symbol: 'GADGET_BACKEND_REPAIR_ID',
    registration: 'gadgetAuditBackendRepairRegistration', dispatch: 'dispatchGadgetAuditBackendRepair' },
  'prime-sql': { id: 'RB-PRIME-SQL-DIAGNOSTICS-001', symbol: 'PRIME_SQL_DIAGNOSTICS_ID',
    registration: 'primeSqlDiagnosticsRegistration', dispatch: 'dispatchPrimeSqlDiagnostics' },
};
const hash = text => crypto.createHash('sha256').update(text).digest('hex');

function parse(text, name, kind) {
  const tree = ts.createSourceFile(name, text, ts.ScriptTarget.Latest, true, kind);
  if (tree.parseDiagnostics.length) throw new Error('Invalid overlay input syntax');
  return tree;
}

function reviewedBody(source, symbol = profiles.backend.symbol) {
  const tree = parse(source, 'reviewed.ts', ts.ScriptKind.TS);
  const matches = [];
  function visit(node) {
    if (ts.isIfStatement(node) && node.expression.getText(tree) === `runbookId === ${symbol}`) {
      matches.push(node.thenStatement.getText(tree));
    }
    ts.forEachChild(node, visit);
  }
  visit(tree);
  if (matches.length !== 1) throw new Error('Canonical backend handler missing or ambiguous');
  const compiled = parse(ts.transpileModule(`async function canonical() ${matches[0]}`, {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS },
  }).outputText, 'reviewed.js', ts.ScriptKind.JS);
  const fn = compiled.statements.find(node => ts.isFunctionDeclaration(node));
  if (!fn?.body) throw new Error('Canonical backend handler compilation failed');
  return fn.body.statements.map(node => node.getText(compiled)).join('\n');
}

function transform(text, expectedHash, source, mode = 'backend') {
  const profile = profiles[mode];
  if (!profile) throw new Error('Unknown overlay profile');
  if (hash(text) !== expectedHash) throw new Error('Immutable base controller hash mismatch');
  const tree = parse(text, 'base.js', ts.ScriptKind.JS);
  const edits = [];
  let registrations = 0, dispatchers = 0;
  const body = reviewedBody(source, profile.symbol);
  function visit(node) {
    if (ts.isVariableStatement(node) && node.declarationList.declarations.some(
      d => d.name.getText(tree) === 'EMERGENCY_PAYROLL_RUNBOOKS'
    )) {
      edits.push({ position: node.end,
        value: `\nEMERGENCY_PAYROLL_RUNBOOKS.push(require("./gadgetAuditBackendRepair").${profile.registration}());\n` });
      registrations++;
    }
    if (ts.isIfStatement(node) && node.expression.getText(tree).includes('SCRIPT_RUNBOOK_SCRIPTS[runbookId]')) {
      edits.push({ position: node.getStart(tree),
        value: `if (runbookId === ${JSON.stringify(profile.id)}) {
          const { ${profile.dispatch} } = require("./gadgetAuditBackendRepair");
          ${body}
        } else ` });
      dispatchers++;
    }
    ts.forEachChild(node, visit);
  }
  visit(tree);
  if (registrations !== 1 || dispatchers !== 1 || edits.length !== 2) {
    throw new Error('Immutable base integration points do not match');
  }
  edits.sort((a, b) => b.position - a.position);
  let updated = text;
  for (const edit of edits) updated = updated.slice(0, edit.position) + edit.value + updated.slice(edit.position);
  parse(updated, 'candidate.js', ts.ScriptKind.JS);
  let reversed = updated;
  for (const edit of edits) {
    const offset = edits.filter(other => other.position < edit.position)
      .reduce((sum, other) => sum + other.value.length, 0);
    const start = edit.position + offset;
    reversed = reversed.slice(0, start) + reversed.slice(start + edit.value.length);
  }
  if (reversed !== text) throw new Error('Controller byte-preservation proof failed');
  return { updated, baseSha256: hash(text), resultSha256: hash(updated), edits: edits.length,
    reviewedHandlerBodySha256: hash(body), reviewedSourceSha256: hash(source) };
}

function prepare(directory, sourcePath, expectedHash, mode = 'backend') {
  const file = path.join(directory, 'index.js');
  const result = transform(fs.readFileSync(file, 'utf8'), expectedHash, fs.readFileSync(sourcePath, 'utf8'), mode);
  const registration = require(path.join(directory, 'gadgetAuditBackendRepair.js'));
  if (registration[profiles[mode].registration]({}).runbookId !== profiles[mode].id) {
    throw new Error('Backend registration identity mismatch');
  }
  fs.writeFileSync(file, result.updated);
  const { updated, ...proof } = result;
  fs.writeFileSync(path.join(directory, 'gadget-backend-repair-overlay-receipt.json'), JSON.stringify(proof, null, 2));
  return proof;
}

module.exports = { transform, reviewedBody, prepare };
if (require.main === module) {
  console.log(JSON.stringify(prepare(path.resolve(process.argv[2]), path.resolve(process.argv[3]), process.argv[4], process.argv[5] || 'backend')));
}
