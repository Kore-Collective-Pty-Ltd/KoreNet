const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');

const BASE_CONTROLLER = '49c9420fee5882efbc8108df2947191a94af7f39a4bf9c0b607a48fe828ff82e';
const RUNBOOK = 'RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001';
const REDIS = 'RB-MCP-REDIS-ROLLOUT-001';
const hash = input => crypto.createHash('sha256').update(input).digest('hex');
const parse = text => ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);

function visit(source, predicate) {
  const matches = [];
  function walk(node) {
    if (predicate(node)) matches.push(node);
    ts.forEachChild(node, walk);
  }
  walk(source);
  return matches;
}

function prepare(live, compiledSource, profile = 'Ingress') {
  const definitions = {
    InvestecDiagnosticCurrent: { baseline: '1311aae6fa3b3e9f3776d00dc069a0b841556e8ec3b17d061c4229f33cabc90b',
      module: 'investecPbDiagnosticRolloutRegistration', factory: 'investecPbDiagnosticRolloutRegistration',
      runbook: 'RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001', id: 'INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID' },
    InvestecDiagnostic: { baseline: 'e8b174c76f06ad883c1f80227f87c4d12eea245d059fe3a9d407ef6747a67f2d',
      module: 'investecPbDiagnosticRolloutRegistration', factory: 'investecPbDiagnosticRolloutRegistration',
      runbook: 'RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001', id: 'INVESTEC_PB_DIAGNOSTIC_ROLLOUT_ID' },
    Ingress: { baseline: BASE_CONTROLLER, module: 'ingressAtomicRolloutRegistration',
      factory: 'ingressAtomicRolloutRegistration', runbook: RUNBOOK,
      id: 'INGRESS_ATOMIC_ROLLOUT_RUNBOOK_ID' },
    BobMount: { baseline: '006cb57841bff8e6c4c67a6069b9ab90b24a07aa2d304639db80e51a75c59ef0',
      module: 'bobExecutorKeyvaultMountRegistration', factory: 'bobExecutorKeyvaultMountRegistration',
      runbook: 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001', id: 'BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID' },
    BobMountCurrent: { baseline: '12ede6e7ac53c1fe0c01eb067b6039a73b63213f176fa269306d619008190b5b',
      module: 'bobExecutorKeyvaultMountRegistration', factory: 'bobExecutorKeyvaultMountRegistration',
      runbook: 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001', id: 'BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID' },
    BobMount20261020: { baseline: '99e043ab11162d00e753b115348fecf62609de69e63128fb516946af1a339daf',
      module: 'bobExecutorKeyvaultMountRegistration', factory: 'bobExecutorKeyvaultMountRegistration',
      runbook: 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001', id: 'BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID' },
    BobMount20261022Final: { baseline: '52286fc7942fa09e2a11f9c0b10dd84eb7dac63e28f6db29c132ea9382b4105a',
      module: 'bobExecutorKeyvaultMountRegistration', factory: 'bobExecutorKeyvaultMountRegistration',
      runbook: 'RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001', id: 'BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID' },
  };
  const definition = definitions[profile];
  if (!definition) throw new Error('Unknown reviewed registration profile');
  if (hash(live) !== definition.baseline) throw new Error('Unreviewed live controller; reconcile before packaging');
  const original = live.toString('utf8');
  if (original.includes(definition.runbook) || original.includes(`./${definition.module}`))
    throw new Error('Registration already exists; do not duplicate');
  if (!original.includes('async function dispatchSimplePythonRunbookAsync('))
    throw new Error('Live asynchronous dispatcher is missing');
  const baseline = parse(original);
  const source = parse(compiledSource);
  const redisObjects = visit(baseline, node => ts.isObjectLiteralExpression(node)
    && node.properties.some(property => ts.isPropertyAssignment(property)
      && property.name.getText(baseline) === 'runbookId'
      && ts.isStringLiteral(property.initializer) && property.initializer.text === REDIS));
  if (redisObjects.length !== 2) throw new Error('Expected exactly two baseline Redis registration surfaces');
  const imports = visit(source, node => ts.isVariableStatement(node)
    && node.declarationList.declarations.some(declaration =>
      declaration.name.getText(source) === `${definition.module}_1`));
  const spreads = visit(source, node => ts.isSpreadAssignment(node)
    && node.getText(source).includes(`${definition.module}_1.${definition.factory}`));
  const branches = visit(source, node => ts.isIfStatement(node)
    && node.expression.getText(source) ===
      `runbookId === ${definition.module}_1.${definition.id}`);
  const redisBranches = visit(baseline, node => ts.isIfStatement(node)
    && node.expression.getText(baseline) === `runbookId === '${REDIS}'`);
  if (imports.length !== 1 || spreads.length !== 2 || branches.length !== 1 || redisBranches.length !== 1)
    throw new Error('Reviewed source registration/dispatch shape differs');
  if (spreads[0].getText(source) !== spreads[1].getText(source))
    throw new Error('Registry descriptors are inconsistent');
  const addition = `{ ${spreads[0].getText(source)} },\n`;
  const branch = branches[0];
  const insertion = `if (${branch.expression.getText(source)}) ${branch.thenStatement.getText(source)} else `;
  if (!branch.thenStatement.getText(source).includes('await dispatchSimplePythonRunbookAsync('))
    throw new Error('Source dispatcher must remain asynchronous');
  const strict = '"use strict";';
  if (!original.startsWith(strict)) throw new Error('Expected strict CommonJS controller');
  const edits = [
    ...redisObjects.map(node => ({ offset: node.getStart(baseline), text: addition })),
    { offset: redisBranches[0].getStart(baseline), text: insertion },
    { offset: strict.length, text: `\n${imports[0].getText(source)}\n` },
  ].sort((a, b) => b.offset - a.offset);
  let output = original;
  for (const edit of edits) output = output.slice(0, edit.offset) + edit.text + output.slice(edit.offset);
  let reversed = output;
  for (const edit of [...edits].sort((a, b) => a.offset - b.offset)) {
    if (reversed.slice(edit.offset, edit.offset + edit.text.length) !== edit.text)
      throw new Error('Additive patch could not be reversed exactly');
    reversed = reversed.slice(0, edit.offset) + reversed.slice(edit.offset + edit.text.length);
  }
  if (reversed !== original) throw new Error('Unrelated controller bytes changed');
  return {
    output: Buffer.from(output),
    provenance: {
      baselineControllerSha256: definition.baseline,
      profile,
      candidateControllerSha256: hash(output),
      originalControllerRecoverableByteForByte: true,
      addedRegistrySurfaces: 2,
      addedAsynchronousDispatchers: 1,
      liveEnablement: false,
      sharedGateLogicModified: false,
      rbacModified: false,
    },
  };
}

if (require.main === module) {
  const [baselinePath, compiledPath, destination, profile = 'Ingress'] = process.argv.slice(2);
  if (!baselinePath || !compiledPath || !destination) throw new Error('Baseline, compiled source and output directory required');
  if (fs.existsSync(destination)) throw new Error('Output directory must not already exist');
  const result = prepare(fs.readFileSync(baselinePath), fs.readFileSync(compiledPath, 'utf8'), profile);
  fs.mkdirSync(destination, { recursive: true });
  fs.writeFileSync(path.join(destination, 'index.js'), result.output, { flag: 'wx' });
  fs.writeFileSync(path.join(destination, 'provenance.json'), JSON.stringify(result.provenance, null, 2) + '\n', { flag: 'wx' });
}

module.exports = { prepare };
