const { test } = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const vm = require('node:vm');
const { transform } = require('../runtime/prepareGadgetReadOverlay.cjs');
const hash = text => crypto.createHash('sha256').update(text).digest('hex');
const base = `
async function dispatchSimplePythonRunbookAsync(script, correlationId, phrase, runbookId, parameters) {
  return runAsyncProcess("python", [script], {
    env: { KORENET_APPROVED_PUBLIC_KEY_SHA256: arguments[6]?.publicKeySha256 }
  });
}
async function main(runbookId, approvalEnvelope) {
  if (SCRIPT_RUNBOOK_SCRIPTS[runbookId]) {
    const dispatched = await dispatchSimplePythonRunbookAsync(
      SCRIPT_RUNBOOK_SCRIPTS[runbookId], "correlation", "phrase", runbookId, {}, 1800000,
      runbookId === "RB-GADGET-AUDIT-BACKENDS-REPAIR-001" ? {
        expiresAt: approvalEnvelope.expiresAt, publicKeySha256: "public"
      } : undefined);
    if (dispatched.status !== "COMPLETED") {
      throw new Error(\`[RUNBOOK] \${runbookId} failed: \${dispatched.stderrTail}\`);
    }
    return dispatched.status;
  }
}`;

test('exact-base overlay preserves existing controller bytes and syntax', () => {
  const result = transform(base, hash(base));
  assert.equal(result.edits, 6);
  assert.notEqual(result.baseSha256, result.resultSha256);
  assert.match(result.updated, /envelopeJson/);
  assert.match(result.updated, /KORENET_APPROVAL_ENVELOPE_JSON/);
  assert.doesNotThrow(() => new vm.Script(result.updated));
});

test('refuses a changed base or missing integration points', () => {
  assert.throws(() => transform(base + ' ', hash(base)));
  const changed = base.replace('approvalEnvelope.expiresAt', 'anotherExpiry');
  assert.throws(() => transform(changed, hash(changed)));
});

test('handles the reviewed TypeScript CommonJS async-process import', () => {
  const compiled = base.replace('return runAsyncProcess(', 'return (0, asyncProcess_1.runAsyncProcess)(');
  assert.equal(transform(compiled, hash(compiled)).edits, 6);
});

test('only the new grant may return ACCEPTED without being reported completed', async () => {
  const id = 'RB-GADGET-AUDIT-READ-PREREQUISITES-001';
  const updated = transform(base, hash(base)).updated;
  const context = {
    SCRIPT_RUNBOOK_SCRIPTS: { [id]: 'grant.py', other: 'other.py' },
    runAsyncProcess: async () => ({ status: 'COMPLETED', stderrTail: '', stdoutTail: '{}' }),
    buildRunbookExecutionMessage: () => 'diagnostic',
    require: () => ({
      normalizeGadgetGrantDispatch: (runbookId, correlationId, result) =>
        ({ ...result, status: 'ACCEPTED' }),
    }),
  };
  vm.createContext(context);
  vm.runInContext(updated, context);
  assert.equal(await context.main(id, { expiresAt: 'future' }), 'ACCEPTED');
  await assert.rejects(context.main('other', { expiresAt: 'future' }), /failed/);
});
