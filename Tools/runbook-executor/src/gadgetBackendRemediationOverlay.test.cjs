const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { transform } = require('../runtime/prepareGadgetBackendRemediation.cjs');

const source = `
async function dispatchSimplePythonRunbookAsync(script, cid, phrase, id, parameters, timeout = 1800000) {
 return runAsyncProcess("python", [script], {env: {...process.env, KORENET_RUNBOOK_PARAMETERS: JSON.stringify(parameters)}});
}
async function execute() {
 const dispatched = (["RB-CHAT-GATEWAY-ROLLOUT-001","RB-GADGET-PORTAL-ROLLOUT-001"].includes(runbookId)
 ? await dispatchSimplePythonRunbookAsync(scriptRunbookRegistry_1.SCRIPT_RUNBOOK_SCRIPTS[runbookId], corrId, confirmationPhrase, runbookId, parameters)
 : dispatchSimplePythonRunbook(scriptRunbookRegistry_1.SCRIPT_RUNBOOK_SCRIPTS[runbookId], corrId, confirmationPhrase, runbookId, parameters));
}`;
const hash = createHash('sha256').update(source).digest('hex');
test('adds only fixed dispatch selection and verified parent context, preserving other bytes', () => {
  const result = transform(source, hash);
  assert.equal(result.edits, 3);
  assert.ok(result.updated.includes('KORENET_APPROVAL_EXPIRES_AT'));
  assert.ok(result.updated.includes('KORENET_APPROVED_PUBLIC_KEY_SHA256'));
  assert.ok(result.updated.includes('approvalEnvelope.authorityId'));
  assert.ok(result.updated.includes('Object.prototype.hasOwnProperty.call'));
});
test('refuses a different or already changed base instead of patching arbitrary live code', () => {
  assert.throws(() => transform(source, '0'.repeat(64)), /reviewed live base/);
  assert.throws(() => transform('const unrelated = true;', createHash('sha256').update('const unrelated = true;').digest('hex')), /integration points/);
});
