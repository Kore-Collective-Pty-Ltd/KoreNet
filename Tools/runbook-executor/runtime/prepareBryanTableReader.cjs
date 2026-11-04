const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const ts = require('typescript');
const reviewedBaselines = new Set([
  'ae3aee2a0a8c35cbafd902dd82fcffe643fdf9789b3ce41aebd3d58e75e2e24a',
  'a8b34da9f548acbea26da29cf09de3a5b27d9c32e33234471eddc9ba5313a5b8',
  '5e53ad6ca210afdf90462ebafff8b3787b5c185f19f31b2ffbec568adbd170a8',
]);
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const parse = text => ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
function find(source, predicate) {
  const result = [];
  function walk(node) {
    if (predicate(node)) result.push(node);
    ts.forEachChild(node, walk);
  }
  walk(source);
  return result;
}
function prepare(baseline, compiled) {
  const baselineSha256 = hash(baseline);
  if (!reviewedBaselines.has(baselineSha256)) throw new Error('Unreviewed live controller; refresh and review before packaging');
  const before = baseline.toString('utf8');
  if (before.includes('./bryanApprovalTableReaderRunbook')) throw new Error('Adapter already present');
  const live = parse(before);
  const source = parse(compiled);
  const imports = find(source, node => ts.isVariableStatement(node) &&
    node.declarationList.declarations.some(d => d.name.getText(source) === 'bryanApprovalTableReaderRunbook_1'));
  const descriptors = find(source, node => ts.isSpreadAssignment(node) &&
    node.getText(source).includes('bryanApprovalTableReaderRunbook_1.bryanApprovalTableReaderRegistration'));
  const branch = find(source, node => ts.isIfStatement(node) && node.expression.getText(source) ===
    'runbookId === bryanApprovalTableReaderRunbook_1.BRYAN_APPROVAL_TABLE_READER_RUNBOOK_ID');
  const anchors = find(live, node => ts.isObjectLiteralExpression(node) && node.properties.some(property =>
    ts.isSpreadAssignment(property) && property.getText(live).includes('bobExecutorKeyvaultMountRegistration_1.bobExecutorKeyvaultMountRegistration')));
  const dispatch = find(live, node => ts.isIfStatement(node) && node.expression.getText(live) ===
    'runbookId === bobExecutorKeyvaultMountRegistration_1.BOB_EXECUTOR_KEYVAULT_MOUNT_RUNBOOK_ID');
  if (imports.length !== 1 || descriptors.length !== 2 || branch.length !== 1 || anchors.length !== 2 ||
      dispatch.length !== 1 || descriptors[0].getText(source) !== descriptors[1].getText(source) ||
      !branch[0].thenStatement.getText(source).includes('await (0, bryanApprovalTableReaderRunbook_1.dispatchBryanApprovalTableReaderRunbook)'))
    throw new Error('Registration or async dispatcher shape differs');
  const strict = '"use strict";';
  if (!before.startsWith(strict)) throw new Error('Expected strict CommonJS');
  const edits = [
    { offset: strict.length, text: `\n${imports[0].getText(source)}\n` },
    ...anchors.map(node => ({ offset: node.getStart(live), text: `{ ${descriptors[0].getText(source)} },\n` })),
    { offset: dispatch[0].getStart(live),
      text: `if (${branch[0].expression.getText(source)}) ${branch[0].thenStatement.getText(source)} else ` },
  ].sort((a, b) => b.offset - a.offset);
  let output = before;
  for (const edit of edits) output = output.slice(0, edit.offset) + edit.text + output.slice(edit.offset);
  let reverse = output;
  for (const edit of [...edits].reverse()) {
    if (reverse.slice(edit.offset, edit.offset + edit.text.length) !== edit.text) throw new Error('Non-additive patch');
    reverse = reverse.slice(0, edit.offset) + reverse.slice(edit.offset + edit.text.length);
  }
  if (reverse !== before) throw new Error('Unrelated controller changes');
  return { output: Buffer.from(output), provenance: {
    baselineControllerSha256: baselineSha256, candidateControllerSha256: hash(output),
    originalControllerRecoverableByteForByte: true, addedRegistrationSurfaces: 2, addedAsyncDispatchers: 1,
    gateLogicChanged: false, productionMutationPerformed: false,
  } };
}
if (require.main === module) {
  const [baseline, compiled, destination] = process.argv.slice(2);
  if (!baseline || !compiled || !destination || fs.existsSync(destination)) throw new Error('Unique output and both inputs required');
  const result = prepare(fs.readFileSync(baseline), fs.readFileSync(compiled, 'utf8'));
  fs.mkdirSync(destination);
  fs.writeFileSync(path.join(destination, 'index.js'), result.output, { flag: 'wx' });
  fs.writeFileSync(path.join(destination, 'provenance.json'), JSON.stringify(result.provenance, null, 2) + '\n', { flag: 'wx' });
}
module.exports = { prepare };
