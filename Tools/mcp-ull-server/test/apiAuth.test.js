const assert = require('node:assert/strict');
const { apiBearer, apiDenial, resolveApiAuth } = require('../dist/apiAuth.js');

const env = {
  ULL_API_AUTH_MODE: 'workload-identity',
  KORENET_API_BASE_URL: 'https://api.korenet.cloud',
  KORENET_API_SCOPE: 'api://korenet-production/.default',
  AZURE_TENANT_ID: 'tenant',
  AZURE_CLIENT_ID: 'client',
  AZURE_FEDERATED_TOKEN_FILE: '/projected/token',
  KORENET_API_BEARER: 'ignored',
};

test('AKS requests the scoped SDK token on each read, ignoring static overrides', async () => {
  const auth = resolveApiAuth(env);
  assert.equal(auth.workload, true);
  assert.equal(auth.bearer, undefined);
  let reads = 0;
  const source = { getToken: async scope => {
    assert.equal(scope, env.KORENET_API_SCOPE);
    return { token: String(++reads), expiresOnTimestamp: Date.now() + 60000 };
  } };
  assert.equal(await apiBearer(auth, source), '1');
  assert.equal(await apiBearer(auth, source), '2');
});

test('no fallback on rejected, expired or missing workload tokens', async () => {
  const auth = resolveApiAuth(env);
  for (const token of [null, { token: 'expired', expiresOnTimestamp: 1 }]) {
    await assert.rejects(apiBearer(auth, { getToken: async () => token }), /missing or expired/);
  }
  await assert.rejects(apiBearer(auth, {
    getToken: async () => { throw new Error('sensitive detail'); },
  }), /^Error: ULL API token acquisition failed$/);
});

test('misdirected or incomplete workload configuration fails closed', () => {
  for (const key of Object.keys(env).filter(k => k !== 'KORENET_API_BEARER')) {
    assert.throws(() => resolveApiAuth({ ...env, [key]: '' }));
  }
});

test('API denial retains the status and excludes query details', () => {
  for (const status of [401, 403]) {
    const err = apiDenial(status, '/status?details=private');
    assert.equal(err.statusCode, status);
    assert.equal(err.message.includes('private'), false);
  }
});

test('preserves explicit bearer for existing deployments without the AKS mode', async () => {
  const auth = resolveApiAuth({ KORENET_API_BEARER: 'existing' });
  assert.equal(await apiBearer(auth, {}), 'existing');
});
