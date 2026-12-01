const test = require('node:test');
const assert = require('node:assert/strict');
const { transform } = require('../runtime/prepareChatGadgetOverlay.cjs');

test('adds only target registrations and asynchronous target dispatch', () => {
  const source = `const EMERGENCY_PAYROLL_RUNBOOKS = [];
async function dispatch(runbookId) {
  if (scriptRunbookRegistry_1.SCRIPT_RUNBOOK_SCRIPTS[runbookId]) {
    const dispatched = dispatchSimplePythonRunbook(scriptRunbookRegistry_1.SCRIPT_RUNBOOK_SCRIPTS[runbookId], cid, phrase, runbookId, parameters);
  }
}`;
  const result = transform(source, 'index.js', 'executor');
  assert.equal(result.edits, 2);
  assert.ok(result.updated.includes('await dispatchSimplePythonRunbookAsync('));
  assert.ok(result.updated.includes('const EMERGENCY_PAYROLL_RUNBOOKS = [];'));
});

test('adds only audit profiles without making templates executable', () => {
  const source = `function proposal() { const redisTemplate = registered.parameterProfile === 'redis-mcp'
    ? registeredRolloutRunbooks_1.createRedisRolloutTemplate(image) : undefined;
    return { executable: redisTemplate?.executable ?? true, confirmationPhrase: redisTemplate ? null : phrase }; }`;
  const result = transform(source, 'index.js', 'golive');
  assert.equal(result.edits, 1);
  assert.ok(result.updated.includes('chatGadgetRolloutProfiles'));
  assert.ok(result.updated.includes('confirmationPhrase: redisTemplate ? null : phrase'));
});

test('refuses an unexpected or ambiguous live base', () => {
  assert.throws(() => transform('const x = [];', 'index.js', 'executor'), /reviewed/);
  assert.throws(() => transform('const x = ;', 'index.js', 'executor'), /syntax/);
});

test('convergence removes cached authority reads and checks the current source during readiness', () => {
  const source = `const EMERGENCY_PAYROLL_RUNBOOKS = [];
let _trustedAuthorities;
function getTrustedAuthorities() {
 if (!_trustedAuthorities) _trustedAuthorities = (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)();
 return _trustedAuthorities;
}
const readiness = (0, executorReadiness_1.createExecutorReadiness)({configuration: async () => { checkOtherSettings(); }});
async function dispatch(runbookId) {
 const dispatched = dispatchSimplePythonRunbook(scriptRunbookRegistry_1.SCRIPT_RUNBOOK_SCRIPTS[runbookId], cid, phrase, runbookId, parameters);
}`;
  const result = transform(source, 'index.js', 'executor', true);
  assert.equal(result.edits, 4);
  assert.ok(result.updated.includes('function getTrustedAuthorities() { return (0, approvalEnvelope_1.loadTrustedAuthoritiesFromEnv)(); }'));
  assert.ok(result.updated.includes('getTrustedAuthorities();\n checkOtherSettings();'));
});
