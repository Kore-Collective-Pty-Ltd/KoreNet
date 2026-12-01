// Build-time, syntax-checked registration overlay. Existing gate code is preserved.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');

const ids = ['RB-CHAT-GATEWAY-ROLLOUT-001', 'RB-GADGET-PORTAL-ROLLOUT-001'];
const targets = ['korenet-copilot/chat-gateway', 'default/gadget-portal'];
const sha = value => crypto.createHash('sha256').update(value).digest('hex');

function syntax(text, filename) {
  const ast = ts.createSourceFile(filename, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
  if (ast.parseDiagnostics.length) throw new Error('Base runtime JavaScript failed syntax validation');
  return ast;
}

function transform(text, filename, mode, convergeAuthorities = false) {
  const ast = syntax(text, filename);
  const edits = [];
  let registrations = 0;
  let dispatchers = 0;
  let authorityReaders = 0;
  let readinessChecks = 0;
  const walk = node => {
    if (mode === 'executor' && ts.isVariableStatement(node) &&
        node.declarationList.declarations.some(d => d.name.getText(ast) === 'EMERGENCY_PAYROLL_RUNBOOKS')) {
      if (node.parent !== ast) throw new Error('Unexpected runtime registration scope');
      edits.push({ start: node.end, end: node.end,
        value: '\nEMERGENCY_PAYROLL_RUNBOOKS.push(...require("./chatGadgetRolloutRegistration").chatGadgetRolloutRegistrations());\n' });
      registrations++;
    }
    if (mode === 'executor' && ts.isCallExpression(node) &&
        node.expression.getText(ast) === 'dispatchSimplePythonRunbook' &&
        node.arguments[0]?.getText(ast).includes('SCRIPT_RUNBOOK_SCRIPTS[runbookId]')) {
      const original = node.getText(ast);
      const args = node.arguments.map(a => a.getText(ast)).join(', ');
      edits.push({ start: node.getStart(ast), end: node.end,
        value: `(${JSON.stringify(ids)}.includes(runbookId) ? await dispatchSimplePythonRunbookAsync(${args}) : ${original})` });
      dispatchers++;
    }
    if (mode === 'golive' && ts.isVariableDeclaration(node) &&
        node.name.getText(ast) === 'redisTemplate' && node.initializer) {
      const original = node.initializer.getText(ast);
      if (!original.includes('createRedisRolloutTemplate')) throw new Error('Unknown proposal profile expression');
      edits.push({ start: node.initializer.getStart(ast), end: node.initializer.end,
        value: `((registered.parameterProfile === "chat-audit" || registered.parameterProfile === "gadget-audit") ? require("./chatGadgetRolloutProfiles").createAuditRolloutTemplate(registered.parameterProfile, image) : (${original}))` });
      dispatchers++;
    }
    if (mode === 'executor' && convergeAuthorities && ts.isFunctionDeclaration(node) &&
        node.name?.text === 'getTrustedAuthorities' && node.body) {
      const calls = [];
      const find = child => {
        if (ts.isCallExpression(child) && child.expression.getText(ast).includes('.loadTrustedAuthoritiesFromEnv')) calls.push(child);
        ts.forEachChild(child, find);
      };
      find(node.body);
      if (calls.length !== 1 || !node.body.getText(ast).includes('_trustedAuthorities')) {
        throw new Error('Unknown cached authority reader');
      }
      edits.push({ start: node.body.getStart(ast), end: node.body.end,
        value: `{ return ${calls[0].expression.getText(ast)}(); }` });
      authorityReaders++;
    }
    if (mode === 'executor' && convergeAuthorities && ts.isCallExpression(node) &&
        node.expression.getText(ast).includes('.createExecutorReadiness')) {
      const object = node.arguments[0];
      if (!object || !ts.isObjectLiteralExpression(object)) throw new Error('Unknown readiness dependency contract');
      const configuration = object.properties.filter(property => ts.isPropertyAssignment(property) &&
        property.name.getText(ast) === 'configuration');
      if (configuration.length !== 1 || !ts.isArrowFunction(configuration[0].initializer) ||
          !ts.isBlock(configuration[0].initializer.body)) throw new Error('Unknown readiness configuration stage');
      const body = configuration[0].initializer.body;
      edits.push({ start: body.getStart(ast) + 1, end: body.getStart(ast) + 1,
        value: '\ngetTrustedAuthorities();\n' });
      readinessChecks++;
    }
    ts.forEachChild(node, walk);
  };
  walk(ast);
  if (dispatchers !== 1 || registrations !== (mode === 'executor' ? 1 : 0)) {
    throw new Error('Live base does not match the reviewed registration/dispatch structure');
  }
  if (convergeAuthorities && (mode !== 'executor' || authorityReaders !== 1 || readinessChecks !== 1)) {
    throw new Error('Authority convergence requires exact cache and readiness integration points');
  }
  let updated = text;
  for (const edit of edits.sort((a, b) => b.start - a.start)) {
    updated = updated.slice(0, edit.start) + edit.value + updated.slice(edit.end);
  }
  syntax(updated, filename);
  // Independently reverse just the authorized replacements; all remaining bytes
  // must equal the immutable base, including every pre-existing gate.
  let restored = updated;
  for (const edit of edits) {
    const offset = edits.filter(e => e.start < edit.start)
      .reduce((n, e) => n + e.value.length - (e.end - e.start), 0);
    const start = edit.start + offset;
    restored = restored.slice(0, start) + text.slice(edit.start, edit.end) + restored.slice(start + edit.value.length);
  }
  if (restored !== text) throw new Error('Overlay preservation proof failed');
  return { updated, edits: edits.length, baseSha256: sha(text), resultSha256: sha(updated) };
}

function registryAppend(filename, exportName, additions) {
  const original = fs.readFileSync(filename, 'utf8');
  const registry = require(path.resolve(filename))[exportName];
  if (!registry || typeof registry !== 'object') throw new Error('Base registry export missing');
  for (const [key, value] of Object.entries(additions)) {
    if (registry[key] !== undefined && JSON.stringify(registry[key]) !== JSON.stringify(value)) {
      throw new Error(`Conflicting live registration: ${key}`);
    }
  }
  const suffix = `\nObject.assign(exports.${exportName}, ${JSON.stringify(additions)});\n`;
  const updated = original + suffix;
  syntax(updated, filename);
  fs.writeFileSync(filename, updated);
  return { baseSha256: sha(original), resultSha256: sha(updated),
    preservedOriginalBytes: updated.startsWith(original), addedKeys: Object.keys(additions) };
}

function prepare(mode, directory, convergeAuthorities = false) {
  if (!['executor', 'golive'].includes(mode)) throw new Error('Unknown overlay mode');
  const index = path.join(directory, 'index.js');
  const result = transform(fs.readFileSync(index, 'utf8'), index, mode, convergeAuthorities);
  const additions = mode === 'executor'
    ? require(path.join(directory, 'chatGadgetRolloutRegistration.js')).CHAT_GADGET_SCRIPT_HANDLERS
    : Object.fromEntries(targets.map(target => [
      target, require(path.join(directory, 'chatGadgetRolloutProfiles.js')).REGISTERED_ROLLOUT_RUNBOOKS[target],
    ]));
  if (Object.keys(additions).length !== 2 || Object.values(additions).some(v => !v)) {
    throw new Error('Only the two reviewed rollout registrations may be added');
  }
  const registry = registryAppend(path.join(directory,
    mode === 'executor' ? 'scriptRunbookRegistry.js' : 'registeredRolloutRunbooks.js'),
  mode === 'executor' ? 'SCRIPT_RUNBOOK_SCRIPTS' : 'REGISTERED_ROLLOUT_RUNBOOKS', additions);
  fs.writeFileSync(index, result.updated);
  let authoritySource;
  if (convergeAuthorities) {
    const filename = path.join(directory, 'approvalEnvelope.js');
    const original = fs.readFileSync(filename, 'utf8');
    const source = path.join(directory, 'authority-registry-source.js');
    if (!fs.existsSync(source) || !original.includes('exports.loadTrustedAuthoritiesFromEnv')) {
      throw new Error('Authority registry source module or existing export missing');
    }
    const updated = original + '\nconst baseAuthorityLoader = exports.loadTrustedAuthoritiesFromEnv;\n' +
      'exports.loadTrustedAuthoritiesFromEnv = function(value) {\n' +
      'return baseAuthorityLoader(value === undefined ? require("./authority-registry-source").readAuthorityRegistrySource().value : value);\n};\n';
    syntax(updated, filename);
    fs.writeFileSync(filename, updated);
    authoritySource = { baseSha256: sha(original), resultSha256: sha(updated), preservedOriginalBytes: true };
  }
  const receipt = { mode, status: 'BASE_PRESERVED_REGISTRATIONS_ADDED',
    index: { edits: result.edits, baseSha256: result.baseSha256, resultSha256: result.resultSha256 },
    registry, gatesModified: false, authoritySourceUpdated: convergeAuthorities, authoritySource };
  fs.writeFileSync(path.join(directory, 'chat-gadget-overlay-receipt.json'), JSON.stringify(receipt, null, 2));
  return receipt;
}

module.exports = { transform, registryAppend, prepare };
if (require.main === module) {
  const converge = process.argv[4] === 'authority-convergence';
  if (process.argv[4] && !converge) throw new Error('Unknown overlay option');
  console.log(JSON.stringify(prepare(process.argv[2], path.resolve(process.argv[3]), converge)));
}
