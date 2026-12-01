'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const vm = require('node:vm');
const ts = require('../../Tools/runbook-executor/node_modules/typescript');
const targetModule = './pcfPreservationStorageRunbook';
const identifier = 'PCF_PRESERVATION_STORAGE_ID';
const anchorModule = './evidenceStorageMigrationRunbook';
const printer = ts.createPrinter({ removeComments: true, newLine: ts.NewLineKind.LineFeed });
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const check = (condition, message) => { if (!condition) throw new Error(message); };
function parse(text) {
    const source = ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
    check(source.parseDiagnostics.length === 0, 'Invalid JavaScript AST');
    new vm.Script(text, { filename: 'index.js' });
    return source;
}
function find(root, predicate) {
    const matches = [];
    function visit(node) { if (predicate(node)) matches.push(node); ts.forEachChild(node, visit); }
    visit(root);
    return matches;
}
function only(matches, label) { check(matches.length === 1, `Expected exactly one ${label}`); return matches[0]; }
const emit = (node, source) => printer.printNode(ts.EmitHint.Unspecified, node, source);
function moduleInfo(node) {
    if (!ts.isVariableStatement(node) || node.declarationList.declarations.length !== 1) return null;
    const declaration = node.declarationList.declarations[0];
    const call = declaration.initializer;
    if (!ts.isIdentifier(declaration.name) || !call || !ts.isCallExpression(call)
        || !ts.isIdentifier(call.expression) || call.expression.text !== 'require'
        || call.arguments.length !== 1 || !ts.isStringLiteral(call.arguments[0])) return null;
    return { name: call.arguments[0].text, alias: declaration.name.text };
}
const property = (node, alias, name) => ts.isPropertyAccessExpression(node)
    && ts.isIdentifier(node.expression) && node.expression.text === alias && node.name.text === name;
const dispatch = (node, alias, name) => ts.isIfStatement(node) && ts.isBinaryExpression(node.expression)
    && node.expression.operatorToken.kind === ts.SyntaxKind.EqualsEqualsEqualsToken
    && ts.isIdentifier(node.expression.left) && node.expression.left.text === 'runbookId'
    && property(node.expression.right, alias, name);
const entries = (source, alias) => find(source, node => ts.isObjectLiteralExpression(node)
    && node.properties.some(item => ts.isSpreadAssignment(item)
        && property(item.expression, alias, 'pcfPreservationStorageRegistration')));
function owner(entry) {
    check(ts.isArrayLiteralExpression(entry.parent) && ts.isVariableDeclaration(entry.parent.parent)
        && ts.isIdentifier(entry.parent.parent.name), 'Catalog entry has no named array owner');
    return entry.parent.parent.name.text;
}
const array = (source, name) => only(find(source, node => ts.isVariableDeclaration(node)
    && ts.isIdentifier(node.name) && node.name.text === name && node.initializer
    && ts.isArrayLiteralExpression(node.initializer)), `array ${name}`).initializer;
function edit(text, changes) {
    let boundary = text.length;
    for (const change of [...changes].sort((left, right) => right.start - left.start)) {
        check(change.end <= boundary && change.start <= change.end, 'Overlapping changes');
        text = text.slice(0, change.start) + change.text + text.slice(change.end);
        boundary = change.start;
    }
    return text;
}
function compileOverlay(baseText, candidateText) {
    const base = parse(baseText);
    const candidate = parse(candidateText);
    check(find(base, node => (ts.isIdentifier(node) && node.text === identifier)
        || (ts.isStringLiteral(node) && [targetModule, 'RB-PCF-PRESERVATION-STORAGE-PROVISION-001'].includes(node.text))).length === 0,
    'Base already contains PCF preservation');
    const imported = only(candidate.statements.filter(node => moduleInfo(node)?.name === targetModule), 'PCF import');
    const alias = moduleInfo(imported).alias;
    check(find(base, node => ts.isIdentifier(node) && node.text === alias).length === 0, 'Base alias collision');
    check(find(candidate, node => ts.isVariableDeclaration(node) && ts.isIdentifier(node.name)
        && node.name.text === alias).length === 1, 'Candidate alias collision');
    const additions = entries(candidate, alias);
    check(additions.length === 2, 'Expected two PCF catalogue entries');
    const owners = additions.map(owner);
    check(new Set(owners).size === 2, 'Catalogue owners must be distinct');
    for (const entry of additions) {
        check(entry.properties.length === 2, 'Unexpected PCF catalogue override');
        const disabled = only(entry.properties.filter(item => ts.isPropertyAssignment(item)
            && item.name.getText(candidate) === 'disabledForExecution'), 'disabled flag');
        const call = disabled.initializer;
        check(ts.isCallExpression(call) && ts.isIdentifier(call.expression) && call.expression.text === 'parseBooleanEnv'
            && call.arguments.length === 2 && ts.isStringLiteral(call.arguments[0])
            && call.arguments[0].text === 'RUNBOOK_DISABLE_PCF_PRESERVATION_STORAGE'
            && call.arguments[1].kind === ts.SyntaxKind.TrueKeyword, 'Source must stay disabled by default');
    }
    const branch = only(find(candidate, node => dispatch(node, alias, identifier)), 'PCF dispatch');
    const anchor = source => {
        const statement = only(source.statements.filter(node => moduleInfo(node)?.name === anchorModule), 'anchor import');
        return only(find(source, node => dispatch(node, moduleInfo(statement).alias, 'EVIDENCE_STORAGE_MIGRATION_RUNBOOK_ID')), 'anchor dispatch');
    };
    check(ts.isBlock(branch.thenStatement) && branch.elseStatement === anchor(candidate), 'Unexpected PCF dispatch position');
    const target = anchor(base);
    check(ts.isIfStatement(target.parent) && target.parent.elseStatement === target, 'Anchor must be an else-if');
    const importAnchor = only(base.statements.filter(node => moduleInfo(node)).slice(0, 1), 'import anchor');
    const changes = [{ start: importAnchor.getStart(base), end: importAnchor.getStart(base), text: emit(imported, candidate) + '\n' }];
    additions.forEach((entry, index) => {
        const targetArray = array(base, owners[index]);
        changes.push({ start: targetArray.getEnd() - 1, end: targetArray.getEnd() - 1,
            text: `${targetArray.elements.length && !targetArray.elements.hasTrailingComma ? ',' : ''}\n${emit(entry, candidate)},\n` });
    });
    changes.push({ start: target.getStart(base), end: target.getStart(base),
        text: `if (${emit(branch.expression, candidate)}) ${emit(branch.thenStatement, candidate)} else ` });
    const output = edit(baseText, changes);
    const modified = parse(output);
    const insertedImport = only(modified.statements.filter(node => moduleInfo(node)?.name === targetModule), 'inserted import');
    const removals = [{ start: insertedImport.getStart(modified), end: insertedImport.getEnd(), text: '' }];
    const inserted = entries(modified, alias);
    check(inserted.length === 2, 'Inserted catalogue count differs');
    inserted.forEach((entry, index) => {
        const targetArray = entry.parent;
        check(owner(entry) === owners[index] && targetArray.elements.at(-1) === entry, 'Unexpected inserted position');
        const original = array(base, owners[index]);
        const start = targetArray.elements.length > 1 ? targetArray.elements.at(-2).getEnd() : targetArray.getStart(modified) + 1;
        const oldStart = original.elements.length ? original.elements.at(-1).getEnd() : original.getStart(base) + 1;
        removals.push({ start, end: targetArray.getEnd() - 1, text: baseText.slice(oldStart, original.getEnd() - 1) });
    });
    const insertedBranch = only(find(modified, node => dispatch(node, alias, identifier)), 'inserted dispatch');
    check(insertedBranch.elseStatement, 'Preserved branch missing');
    removals.push({ start: insertedBranch.getStart(modified), end: insertedBranch.elseStatement.getStart(modified), text: '' });
    const canonical = printer.printFile(base);
    check(printer.printFile(parse(edit(output, removals))) === canonical, 'Non-PCF AST parity failed');
    return { output, proof: { baseSha256: hash(baseText), candidateSha256: hash(candidateText), overlaySha256: hash(output),
        nonPcfAstParity: 'PASS', baseCanonicalAstSha256: hash(canonical),
        additionCounts: { requires: 1, catalogEntries: 2, dispatchBranches: 1 }, deploymentPerformed: false } };
}
function prepareOverlay(basePath, candidatePath, directory) {
    check(basePath && candidatePath && directory && !fs.existsSync(directory), 'Explicit fresh output directory required');
    const { output, proof } = compileOverlay(fs.readFileSync(basePath, 'utf8'), fs.readFileSync(candidatePath, 'utf8'));
    const emitted = ts.transpileModule(output, { fileName: 'index.js', compilerOptions: {
        allowJs: true, target: ts.ScriptTarget.ESNext, module: ts.ModuleKind.CommonJS, sourceMap: true,
    } });
    check(printer.printFile(parse(emitted.outputText)) === printer.printFile(parse(output)), 'Source-map AST parity failed');
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(path.join(directory, 'index.js'), emitted.outputText, { flag: 'wx' });
    fs.writeFileSync(path.join(directory, 'index.js.map'), emitted.sourceMapText, { flag: 'wx' });
    proof.emittedSha256 = hash(emitted.outputText);
    proof.sourceMapAstParity = 'PASS';
    fs.writeFileSync(path.join(directory, 'proof.json'), JSON.stringify(proof, null, 2) + '\n', { flag: 'wx' });
    return proof;
}
module.exports = { compileOverlay, prepareOverlay };