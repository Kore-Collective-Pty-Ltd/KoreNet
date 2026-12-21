'use strict';

const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const vm = require('node:vm');
const { compileOverlay, prepareOverlay } = require('../../../Scripts/deploy/prepare_eib_executor_overlay.cjs');

const base = `"use strict";
const existing_1 = require('./existing');
const SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID = 'SA';
const catalog = [{runbookId: 'PCF', status: 'SERVING'}];
function listing() { const listedRunbooks = []; return listedRunbooks; }
function runbookResultLogSummary(result) { if (result.pcf) return {pcf: result.pcf}; return {status: result.status, scriptExitCode: result.script.exitCode}; }
async function execute(runbookId, result) {
    await sharedApprovalAndPnrGates();
    if (runbookId === 'PCF') { result = {pcf: 'SERVING'}; }
    else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID) { result = 'SA'; }
    else { throw new Error('unknown'); }
    return result;
}`;
const entry = `{runbookId: eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID,
    disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_EIB_INTEGRATION_ROLLOUT', true),
    title: 'EIB literal preserved'};`;
const candidate = base
    .replace("const existing_1", `const eibDeploymentProposal_1 = require('./eibDeploymentProposal');
const eibIntegrationRolloutRunbook_1 = require('./eibIntegrationRolloutRunbook');
const existing_1`)
    .replace("[{runbookId: 'PCF', status: 'SERVING'}]", `[{runbookId: 'PCF', status: 'UNREVIEWED'}, ${entry.slice(0, -1)}]`)
    .replace('listedRunbooks = []', `listedRunbooks = [${entry.slice(0, -1)}]`)
    .replace('return {status: result.status, scriptExitCode:', "if ('reconciliation' in result) { return {status: result.status}; } return {status: result.status, scriptExitCode:")
    .replace('else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID)', `else if (runbookId === eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID) {
        result = await eibIntegrationRolloutRunbook_1.dispatch({literal: 'DO NOT BORROW BASE TEXT'});
    } else if (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID)`);

test('extracts only six approved additions and proves stripped AST parity', () => {
    const { output, proof } = compileOverlay(base, candidate);
    new vm.Script(output);
    assert.equal(proof.nonEibAstParity, 'PASS');
    assert.equal(proof.baseCanonicalAstSha256, proof.strippedCanonicalAstSha256);
    assert.deepEqual(proof.additionCounts, { requires: 2, catalogEntries: 2, dispatchBranches: 1, loggerGuards: 1 });
    assert.match(output, /status: 'SERVING'/);
    assert.doesNotMatch(output, /UNREVIEWED/);
    assert.match(output, /DO NOT BORROW BASE TEXT/);
    assert.ok(output.indexOf('await sharedApprovalAndPnrGates()') < output.indexOf('if (runbookId === eibDeploymentProposal_1'));
    assert.equal(proof.deploymentPerformed, false);
    assert.equal(compileOverlay(base, candidate).output, output);
});

test('ignores unrelated candidate gate changes, extra entries, and imports', () => {
    const changed = candidate.replace('await sharedApprovalAndPnrGates();', 'bypassGates();')
        .replace("const existing_1", "const unrelated = require('./unreviewed'); const existing_1")
        .replace("status: 'UNREVIEWED'", "status: 'UNREVIEWED', other: true");
    assert.equal(compileOverlay(base, changed).output, compileOverlay(base, candidate).output);
});

for (const [name, broken] of [
    ['missing base array', base.replace('const catalog =', 'const otherCatalog =')],
    ['duplicate base array', base + '\nfunction other() { const catalog = []; }'],
    ['missing dispatch', base.replaceAll('SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID', 'OTHER')],
    ['duplicate dispatch', base + "\nif (runbookId === SA_BANK_EDGE_IMAGES_BUILD_RUNBOOK_ID) {}"],
    ['missing logger', base.replace('function runbookResultLogSummary', 'function otherSummary')],
    ['missing fallback', base.replace('scriptExitCode: result.script.exitCode', 'other: result.status')],
    ['conflicting require', base + '\nconst eibDeploymentProposal_1 = {};'],
    ['existing registration', base + '\nconst prior = {runbookId: other.EIB_DEPLOYMENT_PROPOSAL_ID};'],
]) {
    test(`rejects ${name}`, () => assert.throws(() => compileOverlay(broken, candidate)));
}

for (const [name, broken] of [
    ['missing EIB entry', candidate.replace('listedRunbooks = [', 'listedRunbooks = []; const detached = [')],
    ['duplicate EIB entries', candidate.replace('listedRunbooks = [', `listedRunbooks = [${entry.slice(0, -1)},`)],
    ['missing EIB require', candidate.replace("const eibDeploymentProposal_1 = require('./eibDeploymentProposal');", '')],
    ['missing EIB branch', candidate.replace('runbookId === eibDeploymentProposal_1.EIB_DEPLOYMENT_PROPOSAL_ID', "runbookId === 'OTHER'")],
    ['missing EIB guard', candidate.replace("'reconciliation' in result", "'other' in result")],
    ['enabled default', candidate.replaceAll("ROLLOUT', true", "ROLLOUT', false")],
]) {
    test(`rejects candidate ${name}`, () => assert.throws(() => compileOverlay(base, broken)));
}

test('writes only explicit fresh output paths after validation; invalid inputs emit nothing', () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'eib-overlay-test-'));
    try {
        const basePath = path.join(temporary, 'base.js');
        const candidatePath = path.join(temporary, 'candidate.js');
        const outputDirectory = path.join(temporary, 'output');
        fs.writeFileSync(basePath, base);
        fs.writeFileSync(candidatePath, candidate);
        const proof = prepareOverlay(basePath, candidatePath, outputDirectory);
        assert.deepEqual(fs.readdirSync(outputDirectory).sort(), ['index.js', 'proof.json']);
        assert.deepEqual(JSON.parse(fs.readFileSync(path.join(outputDirectory, 'proof.json'), 'utf8')), proof);
        assert.throws(() => prepareOverlay(basePath, candidatePath, outputDirectory));
        fs.writeFileSync(basePath, base.replace('const catalog =', 'const missing ='));
        const rejected = path.join(temporary, 'rejected');
        assert.throws(() => prepareOverlay(basePath, candidatePath, rejected));
        assert.equal(fs.existsSync(rejected), false);
    } finally {
        fs.rmSync(temporary, { recursive: true, force: true });
    }
});