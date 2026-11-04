'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const vm = require('node:vm');
const ts = require('../../Tools/runbook-executor/node_modules/typescript');

const MODULES = ['./eibDeploymentProposal', './eibIntegrationRolloutRunbook'];
const ID = 'EIB_DEPLOYMENT_PROPOSAL_ID';
const DISPATCH_ANCHOR = 'SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID';
const printer = ts.createPrinter({ removeComments: true, newLine: ts.NewLineKind.LineFeed });
const sha256 = (value) => crypto.createHash('sha256').update(value).digest('hex');

function requireCondition(condition, message) {
    if (!condition) throw new Error(message);
}

function parse(text) {
    const source = ts.createSourceFile('index.js', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
    requireCondition(source.parseDiagnostics.length === 0, 'Invalid JavaScript AST');
    new vm.Script(text, { filename: 'index.js' });
    return source;
}

function find(root, predicate) {
    const matches = [];
    function visit(node) {
        if (predicate(node)) matches.push(node);
        ts.forEachChild(node, visit);
    }
    visit(root);
    return matches;
}

function only(matches, label) {
    requireCondition(matches.length === 1, `Expected exactly one ${label}`);
    return matches[0];
}

function emit(node, source) {
    return printer.printNode(ts.EmitHint.Unspecified, node, source);
}

function requiredModule(node) {
    if (!ts.isVariableStatement(node) || node.declarationList.declarations.length !== 1) return null;
    const declaration = node.declarationList.declarations[0];
    const call = declaration.initializer;
    if (!call || !ts.isCallExpression(call) || !ts.isIdentifier(call.expression)
        || call.expression.text !== 'require' || call.arguments.length !== 1
        || !ts.isStringLiteral(call.arguments[0]) || !ts.isIdentifier(declaration.name)) return null;
    return { module: call.arguments[0].text, identifier: declaration.name.text };
}

function isEibId(node, alias) {
    return ts.isPropertyAccessExpression(node) && ts.isIdentifier(node.expression)
        && node.expression.text === alias && node.name.text === ID;
}

function isDispatch(node, expected) {
    return ts.isIfStatement(node) && ts.isBinaryExpression(node.expression)
        && node.expression.operatorToken.kind === ts.SyntaxKind.EqualsEqualsEqualsToken
        && ts.isIdentifier(node.expression.left) && node.expression.left.text === 'runbookId'
        && expected(node.expression.right);
}

function isGuard(node) {
    return ts.isIfStatement(node) && ts.isBinaryExpression(node.expression)
        && node.expression.operatorToken.kind === ts.SyntaxKind.InKeyword
        && ts.isStringLiteral(node.expression.left) && node.expression.left.text === 'reconciliation'
        && ts.isIdentifier(node.expression.right) && node.expression.right.text === 'result';
}

function logger(source) {
    return only(find(source, (node) => ts.isFunctionDeclaration(node)
        && node.name?.text === 'runbookResultLogSummary' && !!node.body), 'result logger');
}

function fallback(source) {
    const summary = logger(source);
    const statement = summary.body.statements[summary.body.statements.length - 1];
    requireCondition(statement && ts.isReturnStatement(statement)
        && statement.expression && ts.isObjectLiteralExpression(statement.expression)
        && statement.expression.properties.some((property) => ts.isPropertyAssignment(property)
            && property.name.getText(source) === 'scriptExitCode'
            && emit(property.initializer, source) === 'result.script.exitCode'),
    'Missing logger script summary fallback');
    return statement;
}

function entries(source, alias) {
    return find(source, (node) => ts.isObjectLiteralExpression(node)
        && node.properties.some((property) => ts.isPropertyAssignment(property)
            && property.name.getText(source) === 'runbookId' && isEibId(property.initializer, alias)));
}

function arrayOwner(entry) {
    const array = entry.parent;
    requireCondition(ts.isArrayLiteralExpression(array) && ts.isVariableDeclaration(array.parent)
        && ts.isIdentifier(array.parent.name) && array.parent.initializer === array,
    'EIB entry must belong directly to a named array');
    return array.parent.name.text;
}

function namedArray(source, name) {
    return only(find(source, (node) => ts.isVariableDeclaration(node)
        && ts.isIdentifier(node.name) && node.name.text === name
        && node.initializer && ts.isArrayLiteralExpression(node.initializer)), `array ${name}`).initializer;
}

function edit(text, changes) {
    const ordered = [...changes].sort((left, right) => right.start - left.start);
    let boundary = text.length;
    for (const change of ordered) {
        requireCondition(change.end <= boundary && change.start <= change.end, 'Overlapping overlay edits');
        text = text.slice(0, change.start) + change.text + text.slice(change.end);
        boundary = change.start;
    }
    return text;
}

function compileOverlay(baseText, candidateText) {
    const base = parse(baseText);
    const candidate = parse(candidateText);
    requireCondition(find(base, (node) => (ts.isIdentifier(node) && node.text === ID)
        || (ts.isStringLiteral(node) && (MODULES.includes(node.text)
            || node.text === 'RB-EIB-INTEGRATION-ROLLOUT-001'))).length === 0,
    'Base already contains EIB registration or imports');
    const imports = MODULES.map((module) => only(candidate.statements.filter((statement) =>
        requiredModule(statement)?.module === module), `EIB require ${module}`));
    const aliases = imports.map((statement) => requiredModule(statement).identifier);
    requireCondition(new Set(aliases).size === 2, 'Conflicting EIB require identifiers');
    for (const alias of aliases) {
        requireCondition(find(base, (node) => ts.isIdentifier(node) && node.text === alias).length === 0,
            'Conflicting require identifier in base');
        requireCondition(find(candidate, (node) => ts.isVariableDeclaration(node)
            && ts.isIdentifier(node.name) && node.name.text === alias).length === 1,
        'Conflicting require identifier in candidate');
    }
    const additions = entries(candidate, aliases[0]);
    requireCondition(additions.length === 2, 'Expected exactly two EIB catalog/listing entries');
    const owners = additions.map(arrayOwner);
    requireCondition(new Set(owners).size === 2, 'EIB catalog/listing owners must be distinct');
    for (const entry of additions) {
        const disabled = only(entry.properties.filter((property) => ts.isPropertyAssignment(property)
            && property.name.getText(candidate) === 'disabledForExecution'), 'EIB disabled flag');
        requireCondition(emit(disabled.initializer, candidate)
            === "parseBooleanEnv('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true)"
            || emit(disabled.initializer, candidate)
            === 'parseBooleanEnv("RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT", true)',
        'EIB catalog must remain disabled by default');
    }
    const dispatch = only(find(candidate, (node) => isDispatch(node, (value) => isEibId(value, aliases[0]))),
        'candidate EIB dispatch');
    requireCondition(ts.isBlock(dispatch.thenStatement) && dispatch.elseStatement
        && isDispatch(dispatch.elseStatement, (value) => ts.isIdentifier(value)
            && value.text === DISPATCH_ANCHOR), 'EIB dispatch must precede SA dispatch');
    const anchor = only(find(base, (node) => isDispatch(node, (value) => ts.isIdentifier(value)
        && value.text === DISPATCH_ANCHOR)), 'base SA dispatch');
    requireCondition(ts.isIfStatement(anchor.parent) && anchor.parent.elseStatement === anchor,
        'SA dispatch must be in an existing else-if chain');
    const guard = only(logger(candidate).body.statements.filter(isGuard), 'candidate redacted EIB logger guard');
    requireCondition(!guard.elseStatement && ts.isBlock(guard.thenStatement), 'Invalid EIB logger guard');
    const candidateFallback = fallback(candidate);
    requireCondition(logger(candidate).body.statements.at(-2) === guard
        && candidateFallback, 'EIB logger guard must immediately precede fallback');
    requireCondition(logger(base).body.statements.filter(isGuard).length === 0, 'Base already has EIB logger guard');
    const baseFallback = fallback(base);
    const importAnchor = only(base.statements.filter((statement) => requiredModule(statement)).slice(0, 1),
        'base require insertion anchor');
    const changes = [{ start: importAnchor.getStart(base), end: importAnchor.getStart(base),
        text: imports.map((statement) => emit(statement, candidate)).join('\n') + '\n' }];
    additions.forEach((entry, index) => {
        const array = namedArray(base, owners[index]);
        const position = array.getEnd() - 1;
        changes.push({ start: position, end: position,
            text: `${array.elements.length && !array.elements.hasTrailingComma ? ',' : ''}\n${emit(entry, candidate)},\n` });
    });
    changes.push({ start: anchor.getStart(base), end: anchor.getStart(base),
        text: `if (${emit(dispatch.expression, candidate)}) ${emit(dispatch.thenStatement, candidate)} else ` });
    changes.push({ start: baseFallback.getStart(base), end: baseFallback.getStart(base),
        text: emit(guard, candidate) + '\n' });
    const output = edit(baseText, changes);
    const modified = parse(output);
    const removals = [];
    for (const module of MODULES) {
        const statement = only(modified.statements.filter((node) => requiredModule(node)?.module === module),
            'inserted require');
        removals.push({ start: statement.getStart(modified), end: statement.getEnd(), text: '' });
    }
    const insertedEntries = entries(modified, aliases[0]);
    requireCondition(insertedEntries.length === 2, 'Unexpected inserted EIB entry count');
    insertedEntries.forEach((entry, index) => {
        requireCondition(arrayOwner(entry) === owners[index], 'Changed EIB array owner');
        const array = entry.parent;
        requireCondition(array.elements.at(-1) === entry, 'EIB entry must be appended');
        const original = namedArray(base, owners[index]);
        const originalTail = original.elements.length
            ? original.elements.at(-1).getEnd() : original.getStart(base) + 1;
        const modifiedTail = array.elements.length > 1
            ? array.elements.at(-2).getEnd() : array.getStart(modified) + 1;
        removals.push({ start: modifiedTail, end: array.getEnd() - 1,
            text: baseText.slice(originalTail, original.getEnd() - 1) });
    });
    const insertedDispatch = only(find(modified, (node) => isDispatch(node,
        (value) => isEibId(value, aliases[0]))), 'inserted dispatch');
    requireCondition(!!insertedDispatch.elseStatement, 'Missing preserved dispatch');
    removals.push({ start: insertedDispatch.getStart(modified),
        end: insertedDispatch.elseStatement.getStart(modified), text: '' });
    const insertedGuard = only(logger(modified).body.statements.filter(isGuard), 'inserted logger guard');
    removals.push({ start: insertedGuard.getStart(modified), end: fallback(modified).getStart(modified), text: '' });
    const stripped = parse(edit(output, removals));
    const baseCanonical = printer.printFile(base);
    const strippedCanonical = printer.printFile(stripped);
    requireCondition(baseCanonical === strippedCanonical, 'Non-EIB AST parity failed');
    return { output, proof: {
        schemaVersion: 1,
        baseSha256: sha256(baseText),
        candidateSha256: sha256(candidateText),
        overlaySha256: sha256(output),
        sourceRevision: `entrypoint-sha256:${sha256(baseText)}`,
        immutableDigest: `sha256:${sha256(output)}`,
        correlationId: `${sha256(output).slice(0, 8)}-${sha256(output).slice(8, 12)}-4${sha256(output).slice(13, 16)}-8${sha256(output).slice(17, 20)}-${sha256(output).slice(20, 32)}`,
        baseCanonicalAstSha256: sha256(baseCanonical),
        strippedCanonicalAstSha256: sha256(strippedCanonical),
        nonEibAstParity: 'PASS',
        syntaxValidation: 'PASS',
        additionCounts: { requires: 2, catalogEntries: 2, dispatchBranches: 1, loggerGuards: 1 },
        arrayOwners: owners,
        typescriptVersion: ts.version,
        compilerSha256: sha256(fs.readFileSync(__filename)),
        deploymentPerformed: false,
    } };
}

function prepareOverlay(basePath, candidatePath, outputDirectory) {
    requireCondition(basePath && candidatePath && outputDirectory, 'Three explicit paths are required');
    const baseReal = fs.realpathSync(basePath);
    const candidateReal = fs.realpathSync(candidatePath);
    const directory = path.resolve(outputDirectory);
    requireCondition(!fs.existsSync(directory), 'Output directory must not exist');
    requireCondition(baseReal !== candidateReal, 'Base and candidate must be distinct inputs');
    const { output, proof } = compileOverlay(fs.readFileSync(baseReal, 'utf8'), fs.readFileSync(candidateReal, 'utf8'));
    fs.mkdirSync(directory, { recursive: true });
    fs.writeFileSync(path.join(directory, 'index.js'), output, { flag: 'wx' });
    fs.writeFileSync(path.join(directory, 'proof.json'), JSON.stringify(proof, null, 2) + '\n', { flag: 'wx' });
    return proof;
}

module.exports = { compileOverlay, prepareOverlay };

if (require.main === module) {
    try {
        requireCondition(process.argv.length === 5, 'Usage: node prepare_eib_executor_overlay.cjs <base-entrypoint> <compiled-candidate-entrypoint> <new-output-directory>');
        process.stdout.write(JSON.stringify(prepareOverlay(...process.argv.slice(2))) + '\n');
    } catch (error) {
        process.stderr.write(JSON.stringify({ eventType: 'EIB_OVERLAY_REJECTED', message: error.message,
            deploymentPerformed: false }) + '\n');
        process.exitCode = 1;
    }
}