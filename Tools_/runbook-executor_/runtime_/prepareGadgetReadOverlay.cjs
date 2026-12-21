const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');
const { registryAppend } = require('./prepareChatGadgetOverlay.cjs');
const id = 'RB-GADGET-AUDIT-READ-PREREQUISITES-001';
const backend = 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001';
const sha = text => crypto.createHash('sha256').update(text).digest('hex');

function transform(text, expectedHash) {
  if (sha(text) !== expectedHash) throw new Error('Executor differs from reviewed immutable base');
  const ast = ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
  if (ast.parseDiagnostics.length) throw new Error('Invalid base controller JavaScript');
  const edits = [];
  let context = 0, environment = 0, normalized = 0, failures = 0;
  const add = (node, value) => edits.push({ start: node.getStart(ast), end: node.end, value });
  function visit(node) {
    if (ts.isConditionalExpression(node) && ts.isBinaryExpression(node.condition)
      && node.condition.left.getText(ast) === 'runbookId'
      && ts.isStringLiteral(node.condition.right) && node.condition.right.text === backend
      && ts.isObjectLiteralExpression(node.whenTrue)
      && node.whenTrue.getText(ast).includes('approvalEnvelope.expiresAt')) {
      add(node, `(${node.condition.getText(ast)} || runbookId === ${JSON.stringify(id)}) ? {
        ...(${node.whenTrue.getText(ast)}),
        envelopeJson: runbookId === ${JSON.stringify(id)} ? JSON.stringify(approvalEnvelope) : undefined
      } : ${node.whenFalse.getText(ast)}`);
      context++;
    }
    if (ts.isFunctionDeclaration(node) && node.name?.text === 'dispatchSimplePythonRunbookAsync') {
      function inside(child) {
        if (ts.isPropertyAssignment(child) && child.name.getText(ast) === 'env'
          && ts.isObjectLiteralExpression(child.initializer)
          && child.initializer.getText(ast).includes('KORENET_APPROVED_PUBLIC_KEY_SHA256')) {
          add(child.initializer, `{ ...(${child.initializer.getText(ast)}),
            ...(arguments[6]?.envelopeJson ? { KORENET_APPROVAL_ENVELOPE_JSON: arguments[6].envelopeJson } : {}) }`);
          environment++;
        }
        if (ts.isReturnStatement(child) && child.expression && ts.isCallExpression(child.expression)
          && ['runAsyncProcess', '(0, asyncProcess_1.runAsyncProcess)'].includes(child.expression.expression.getText(ast))) {
          edits.push({ start: child.expression.getStart(ast), end: child.expression.getStart(ast),
            value: 'require("./gadgetAuditReadDispatch").normalizeGadgetGrantDispatch(runbookId, correlationId, await (' });
          edits.push({ start: child.expression.end, end: child.expression.end, value: '))' });
          normalized++;
        }
        ts.forEachChild(child, inside);
      }
      inside(node.body);
    }
    if (ts.isIfStatement(node) && node.expression.getText(ast).includes('SCRIPT_RUNBOOK_SCRIPTS[runbookId]')) {
      function failure(child) {
        if (ts.isIfStatement(child)
          && /^dispatched\.status\s*!==\s*['"]COMPLETED['"]$/.test(child.expression.getText(ast))) {
          add(child.expression, `(${child.expression.getText(ast)}) && !(runbookId === ${JSON.stringify(id)} && dispatched.status === "ACCEPTED")`);
          failures++;
          function diagnostic(entry) {
            if (ts.isNewExpression(entry) && entry.expression.getText(ast) === 'Error'
              && entry.arguments?.length === 1 && entry.arguments[0].getText(ast).includes('dispatched.stderrTail')) {
              add(entry.arguments[0], `runbookId === ${JSON.stringify(id)} ? buildRunbookExecutionMessage(runbookId, dispatched) : ${entry.arguments[0].getText(ast)}`);
            }
            ts.forEachChild(entry, diagnostic);
          }
          diagnostic(child.thenStatement);
        }
        ts.forEachChild(child, failure);
      }
      failure(node.thenStatement);
    }
    ts.forEachChild(node, visit);
  }
  visit(ast);
  if (context !== 1 || environment !== 1 || normalized !== 1 || failures !== 1 || edits.length !== 6) {
    throw new Error(`Reviewed integration points missing: context=${context}, env=${environment}, normalized=${normalized}, failures=${failures}, edits=${edits.length}`);
  }
  edits.sort((a, b) => b.start - a.start);
  let updated = text;
  for (const edit of edits) updated = updated.slice(0, edit.start) + edit.value + updated.slice(edit.end);
  if (ts.createSourceFile('candidate.js', updated, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS).parseDiagnostics.length) {
    throw new Error('Invalid candidate controller JavaScript');
  }
  let restored = updated;
  for (const edit of edits) {
    const offset = edits.filter(e => e.start < edit.start)
      .reduce((n, e) => n + e.value.length - (e.end - e.start), 0);
    const start = edit.start + offset;
    restored = restored.slice(0, start) + text.slice(edit.start, edit.end) + restored.slice(start + edit.value.length);
  }
  if (restored !== text) throw new Error('Immutable controller preservation proof failed');
  return { updated, edits: edits.length, baseSha256: sha(text), resultSha256: sha(updated) };
}

function prepare(directory, compiledDirectory, expectedHash) {
  const filename = path.join(directory, 'index.js');
  const result = transform(fs.readFileSync(filename, 'utf8'), expectedHash);
  const addition = require(path.join(compiledDirectory, 'gadgetAuditReadRegistration.js'));
  const registrationFile = path.join(directory, 'chatGadgetRolloutRegistration.js');
  const original = fs.readFileSync(registrationFile, 'utf8');
  const base = require(registrationFile);
  if (base.CHAT_GADGET_SCRIPT_HANDLERS[id] || base.chatGadgetRolloutRegistrations({}).some(r => r.runbookId === id)) {
    throw new Error('Grant already registered; review a new immutable base');
  }
  const suffix = `
Object.assign(exports.CHAT_GADGET_SCRIPT_HANDLERS, { ${JSON.stringify(id)}: ${JSON.stringify(addition.GADGET_AUDIT_READ_SCRIPT)} });
const previousGadgetRegistrations = exports.chatGadgetRolloutRegistrations;
exports.chatGadgetRolloutRegistrations = function(env = process.env) {
  return [...previousGadgetRegistrations(env), require("./gadgetAuditReadRegistration").gadgetAuditReadRegistration(env)];
};
`;
  const registry = registryAppend(path.join(directory, 'scriptRunbookRegistry.js'), 'SCRIPT_RUNBOOK_SCRIPTS',
    { [id]: addition.GADGET_AUDIT_READ_SCRIPT });
  for (const name of ['gadgetAuditReadRegistration.js', 'gadgetAuditReadDispatch.js']) {
    fs.copyFileSync(path.join(compiledDirectory, name), path.join(directory, name));
  }
  fs.writeFileSync(registrationFile, original + suffix);
  fs.writeFileSync(filename, result.updated);
  const receipt = {
    status: 'GADGET_NAMED_READ_WORKFLOW_REGISTERED',
    index: { edits: result.edits, baseSha256: result.baseSha256, resultSha256: result.resultSha256 },
    registry,
    previousRegistrationBytesPreserved: (original + suffix).startsWith(original),
    approvalVerifierAndAuthoritySourceUnchanged: true,
    acceptedIsNotInstallation: true,
  };
  fs.writeFileSync(path.join(directory, 'gadget-read-overlay-receipt.json'), JSON.stringify(receipt, null, 2));
  return receipt;
}

module.exports = { transform, prepare };
if (require.main === module) console.log(JSON.stringify(prepare(path.resolve(process.argv[2]), path.resolve(process.argv[3]), process.argv[4])));
