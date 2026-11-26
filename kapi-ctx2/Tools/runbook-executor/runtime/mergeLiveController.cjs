'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');

const EXPECTED_LIVE_SHA256 = '2af5a9b6586325d8ba5b58baed86f1d0fdae7dadb13c95d8d6856096ff8507ae';
const RECOVERED = [
  'SWIFT_LICK_SIGNER_REPAIR_RUNBOOK_ID',
  'BANK_LEGACY_AUTHORITY_REVOKE_RUNBOOK_ID',
  'SWIFT_CANONICAL_PERSISTENCE_WIRE_RUNBOOK_ID',
  'OMEGAFINAL_VAULT_MIRROR_RECONCILE_RUNBOOK_ID',
];
const hash = value => crypto.createHash('sha256').update(value).digest('hex');

function parse(text, filename) {
  const result = ts.createSourceFile(filename, text, ts.ScriptTarget.Latest, true);
  if (result.parseDiagnostics.length) throw new Error(`Invalid input syntax: ${filename}`);
  return result;
}

function collect(source) {
  const variables = new Map();
  const functions = new Set();
  const registrations = new Map();
  const descriptors = new Map();
  const branches = new Map();
  const arrays = new Map();
  let terminal;
  function visit(node) {
    if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name)) {
      if (node.parent.parent.parent === source) variables.set(node.name.text, node);
      if (node.initializer && ts.isArrayLiteralExpression(node.initializer)) {
        arrays.set(node.name.text, node.initializer);
      }
    }
    if (ts.isFunctionDeclaration(node) && node.parent === source && node.name) {
      functions.add(node.name.text);
    }
    if (ts.isObjectLiteralExpression(node)) {
      const properties = new Map(node.properties.filter(ts.isPropertyAssignment)
        .map(property => [property.name.getText(source), property.initializer]));
      const id = properties.get('runbookId');
      if (id && ts.isIdentifier(id)) {
        if (properties.has('registered')) registrations.set(id.text, node);
        if (properties.has('scriptPath')) descriptors.set(id.text, node);
      }
    }
    if (ts.isIfStatement(node) && ts.isBinaryExpression(node.expression)
      && node.expression.operatorToken.kind === ts.SyntaxKind.EqualsEqualsEqualsToken
      && node.expression.left.getText(source) === 'runbookId'
      && ts.isIdentifier(node.expression.right)) {
      branches.set(node.expression.right.text, node);
    }
    if (ts.isIfStatement(node) && node.elseStatement && ts.isBlock(node.elseStatement)
      && node.elseStatement.getText(source).includes('No dispatcher for runbookId=')) {
      if (terminal) throw new Error('Ambiguous terminal dispatcher');
      terminal = node.elseStatement;
    }
    ts.forEachChild(node, visit);
  }
  visit(source);
  return { variables, functions, registrations, descriptors, branches, arrays, terminal };
}

function recoverText(node, source) {
  const transformed = ts.transform(node, [context => root => {
    function visit(current) {
      if (ts.isPropertyAccessExpression(current)
        && current.expression.getText(source) === 'node_path_1'
        && current.name.text === 'default') {
        return ts.factory.createIdentifier('path');
      }
      return ts.visitEachChild(current, visit, context);
    }
    return ts.visitNode(root, visit);
  }]);
  try {
    const text = ts.createPrinter().printNode(ts.EmitHint.Unspecified,
      transformed.transformed[0], source);
    function check(current) {
      if (ts.isPropertyAccessExpression(current) && ts.isIdentifier(current.expression)
        && /_\d+$/.test(current.expression.text)) {
        throw new Error('Recovered code contains an unresolved compiled import alias');
      }
      ts.forEachChild(current, check);
    }
    check(transformed.transformed[0]);
    return text;
  } finally {
    transformed.dispose();
  }
}

function mergeController(liveText, repositoryText) {
  if (hash(liveText) !== EXPECTED_LIVE_SHA256) {
    throw new Error('Live controller differs from the reviewed pinned digest');
  }
  const live = parse(liveText, 'live.js');
  const repository = parse(repositoryText, 'index.ts');
  const before = collect(live);
  const current = collect(repository);
  const allowed = new Set(RECOVERED);
  for (const name of before.variables.keys()) {
    const initializer = before.variables.get(name).initializer;
    if (name.startsWith('__') || (initializer
      && /\brequire\(/.test(initializer.getText(live)))) continue;
    if (!current.variables.has(name) && !allowed.has(name)) {
      throw new Error(`Unreviewed live-only top-level variable: ${name}`);
    }
  }
  for (const name of before.functions) {
    if (!current.functions.has(name)) throw new Error(`Unreviewed live-only function: ${name}`);
  }
  for (const name of before.branches.keys()) {
    if (!current.branches.has(name) && !allowed.has(name)) {
      throw new Error(`Unreviewed live-only dispatcher: ${name}`);
    }
  }
  const registry = current.arrays.get('EMERGENCY_PAYROLL_RUNBOOKS');
  const descriptorAnchor = current.descriptors.get('KOREONE_CHIP_SQL_SYNC_RUNBOOK_ID')
    ?? current.descriptors.get('CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID');
  if (!registry || !descriptorAnchor || !current.terminal) {
    throw new Error('The shared registry, metadata or gated dispatch insertion point is missing');
  }
  const declarations = [];
  const registrations = [];
  const descriptors = [];
  const branches = [];
  for (const name of RECOVERED) {
    if (current.variables.has(name) || current.registrations.has(name) || current.branches.has(name)) {
      throw new Error(`Recovery would overwrite a repository implementation: ${name}`);
    }
    const variable = before.variables.get(name);
    const registration = before.registrations.get(name);
    const descriptor = before.descriptors.get(name);
    const branch = before.branches.get(name);
    if (!variable || !registration || !branch || !variable.initializer
      || !ts.isStringLiteral(variable.initializer)) {
      throw new Error(`Incomplete live-only runbook implementation: ${name}`);
    }
    declarations.push(`const ${name} = ${variable.initializer.getText(live)};`);
    registrations.push(recoverText(registration, live));
    if (descriptor) descriptors.push(recoverText(descriptor, live));
    branches.push(`if (runbookId === ${name}) ${recoverText(branch.thenStatement, live)}`);
  }
  const edits = [
    { position: registry.parent.parent.parent.getStart(repository),
      text: `// Recovered from the pinned live controller; original Git revision unavailable.\n${declarations.join('\n')}\n` },
    { position: registry.elements.pos, text: `\n${registrations.join(',\n')},\n` },
    ...(descriptors.length ? [{
      position: descriptorAnchor.getStart(repository), text: `${descriptors.join(',\n')},\n`,
    }] : []),
    { position: current.terminal.getStart(repository), text: `${branches.join(' else ')} else ` },
  ].sort((a, b) => b.position - a.position);
  let merged = repositoryText;
  for (const edit of edits) merged = merged.slice(0, edit.position) + edit.text + merged.slice(edit.position);
  const afterSource = parse(merged, 'merged.ts');
  const after = collect(afterSource);
  for (const name of new Set([...before.branches.keys(), ...current.branches.keys()])) {
    if (!after.branches.has(name)) throw new Error(`Dispatcher lost during merge: ${name}`);
  }
  for (const name of RECOVERED) {
    if (!after.registrations.has(name) || (before.descriptors.has(name) && !after.descriptors.has(name))) {
      throw new Error(`Registration lost during merge: ${name}`);
    }
  }
  return {
    source: merged,
    manifest: {
      schema: 'korenet.executor-source-union/v1',
      liveControllerSha256: hash(liveText),
      repositorySourceSha256: hash(repositoryText),
      mergedSourceSha256: hash(merged),
      recoveredRunbooks: RECOVERED.map(name => ({
        symbol: name, runbookId: before.variables.get(name).initializer.text,
      })),
      liveDispatcherCount: before.branches.size,
      repositoryDispatcherCount: current.branches.size,
      mergedDispatcherCount: after.branches.size,
      conflictPolicy: 'repository SQL Server persistence, readiness and shared approval gates; exact live-only runbook bodies',
      originalLiveGitRevision: null,
      deployed: false,
    },
  };
}

function main() {
  const [livePath, sourcePath, manifestPath] = process.argv.slice(2);
  if (!livePath || !sourcePath || !manifestPath) {
    throw new Error('Usage: mergeLiveController.cjs live-index.js repository-index.ts manifest.json');
  }
  const merged = mergeController(fs.readFileSync(livePath, 'utf8'), fs.readFileSync(sourcePath, 'utf8'));
  fs.writeFileSync(sourcePath, merged.source);
  fs.mkdirSync(path.dirname(manifestPath), { recursive: true });
  fs.writeFileSync(manifestPath, JSON.stringify(merged.manifest, null, 2) + '\n');
  process.stdout.write(JSON.stringify(merged.manifest) + '\n');
}

module.exports = { mergeController, collect, parse, RECOVERED, EXPECTED_LIVE_SHA256 };
if (require.main === module) {
  try { main(); } catch (error) {
    process.stderr.write(JSON.stringify({ status: 'MERGE_REJECTED', error: error.message }) + '\n');
    process.exitCode = 1;
  }
}
