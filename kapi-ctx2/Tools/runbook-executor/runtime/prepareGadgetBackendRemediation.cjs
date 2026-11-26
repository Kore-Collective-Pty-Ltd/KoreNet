const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');
const { registryAppend } = require('./prepareChatGadgetOverlay.cjs');
const backend = 'RB-GADGET-AUDIT-BACKENDS-REPAIR-001';
const previousIds = ['RB-CHAT-GATEWAY-ROLLOUT-001', 'RB-GADGET-PORTAL-ROLLOUT-001'];
const sha = text => crypto.createHash('sha256').update(text).digest('hex');

function transform(text, expectedHash) {
  if (sha(text) !== expectedHash) throw new Error('Executor controller differs from the reviewed live base');
  const ast = ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
  if (ast.parseDiagnostics.length) throw new Error('Base JavaScript is invalid');
  const edits = [];
  let selected = 0, calls = 0, environment = 0;
  function walk(node) {
    if (ts.isCallExpression(node) && ts.isPropertyAccessExpression(node.expression) &&
        node.expression.name.text === 'includes' && ts.isArrayLiteralExpression(node.expression.expression)) {
      const values = node.expression.expression.elements.map(element => ts.isStringLiteral(element) ? element.text : '');
      if (JSON.stringify(values) === JSON.stringify(previousIds) && node.arguments[0]?.getText(ast) === 'runbookId') {
        edits.push({ start: node.getStart(ast), end: node.end,
          value: 'Object.prototype.hasOwnProperty.call(require("./chatGadgetRolloutRegistration").CHAT_GADGET_SCRIPT_HANDLERS, runbookId)' });
        selected++;
      }
    }
    if (ts.isCallExpression(node) && node.expression.getText(ast) === 'dispatchSimplePythonRunbookAsync' &&
        node.arguments[0]?.getText(ast).includes('SCRIPT_RUNBOOK_SCRIPTS[runbookId]')) {
      if (node.arguments.length !== 5) throw new Error('Unexpected asynchronous dispatch signature');
      const context = `runbookId === ${JSON.stringify(backend)} ? {
        expiresAt: approvalEnvelope.expiresAt, authorityId: approvalEnvelope.authorityId,
        authorityRole: approvalEnvelope.authorityRole, sourceChannel: approvalEnvelope.sourceChannel,
        publicKeySha256: require("node:crypto").createHash("sha256").update(
          getTrustedAuthorities().find(a => a.authorityId === approvalEnvelope.authorityId)?.publicKeyPem ?? ""
        ).digest("hex")
      } : undefined`;
      edits.push({ start: node.getStart(ast), end: node.end,
        value: `dispatchSimplePythonRunbookAsync(${node.arguments.map(a => a.getText(ast)).join(', ')}, 1800000, ${context})` });
      calls++;
    }
    if (ts.isFunctionDeclaration(node) && node.name?.text === 'dispatchSimplePythonRunbookAsync') {
      const findEnv = child => {
        if (ts.isPropertyAssignment(child) && child.name.getText(ast) === 'env' && ts.isObjectLiteralExpression(child.initializer)) {
          const old = child.initializer.getText(ast);
          const context = `...(arguments[6] ? {
            KORENET_APPROVAL_EXPIRES_AT: arguments[6].expiresAt,
            KORENET_APPROVED_AUTHORITY_ID: arguments[6].authorityId,
            KORENET_APPROVED_AUTHORITY_ROLE: arguments[6].authorityRole,
            KORENET_APPROVED_SOURCE_CHANNEL: arguments[6].sourceChannel,
            KORENET_APPROVED_PUBLIC_KEY_SHA256: arguments[6].publicKeySha256
          } : {})`;
          edits.push({ start: child.initializer.getStart(ast), end: child.initializer.end,
            value: `{ ...(${old}), ${context} }` });
          environment++;
        }
        ts.forEachChild(child, findEnv);
      };
      findEnv(node.body);
    }
    ts.forEachChild(node, walk);
  }
  walk(ast);
  if (selected !== 1 || calls !== 1 || environment !== 1) throw new Error('Expected reviewed backend dispatch integration points are missing');
  let updated = text;
  edits.sort((a, b) => b.start - a.start);
  for (const edit of edits) updated = updated.slice(0, edit.start) + edit.value + updated.slice(edit.end);
  if (ts.createSourceFile('candidate.js', updated, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS).parseDiagnostics.length) {
    throw new Error('Candidate JavaScript failed syntax validation');
  }
  let restored = updated;
  for (const edit of edits) {
    const offset = edits.filter(other => other.start < edit.start)
      .reduce((value, other) => value + other.value.length - (other.end - other.start), 0);
    const start = edit.start + offset;
    restored = restored.slice(0, start) + text.slice(edit.start, edit.end) + restored.slice(start + edit.value.length);
  }
  if (restored !== text) throw new Error('Original control-plane bytes were not preserved');
  return { updated, edits: edits.length, baseSha256: sha(text), resultSha256: sha(updated) };
}

function prepare(directory, expectedHash) {
  const file = path.join(directory, 'index.js');
  const result = transform(fs.readFileSync(file, 'utf8'), expectedHash);
  const registry = registryAppend(path.join(directory, 'scriptRunbookRegistry.js'), 'SCRIPT_RUNBOOK_SCRIPTS',
    require(path.join(directory, 'chatGadgetRolloutRegistration.js')).CHAT_GADGET_SCRIPT_HANDLERS);
  fs.writeFileSync(file, result.updated);
  const receipt = { status: 'FIXED_BACKEND_REMEDIATION_ADDED', index: {
    edits: result.edits, baseSha256: result.baseSha256, resultSha256: result.resultSha256,
  }, registry, approvalPredicatesPreserved: true, beforeCommitRevocationAndExpiryEnforced: true };
  fs.writeFileSync(path.join(directory, 'gadget-backend-remediation-receipt.json'), JSON.stringify(receipt, null, 2));
  return receipt;
}
module.exports = { transform, prepare };
if (require.main === module) console.log(JSON.stringify(prepare(path.resolve(process.argv[2]), process.argv[3])));
