import test from 'node:test';
import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { VerificationError, VerificationProvider } from './verification.mjs';

const context = () => ({ correlationId: randomUUID() });
const binding = () => ({
  tenantId: 'test-tenant', caseId: 'test-case', revision: 2, revisionHash: 'a'.repeat(64),
  evidence: [
    { kind: 'identity_front', reference: 'test-document', sha256: 'b'.repeat(64) },
    { kind: 'selfie', reference: 'test-selfie', sha256: 'c'.repeat(64) },
  ],
  consent: { reference: 'test-consent', sha256: 'd'.repeat(64), version: 'test-v1', acceptedAt: '2026-09-15T00:00:00.000Z' },
});
const jsonResponse = body => new Response(JSON.stringify(body), { headers: { 'content-type': 'application/json' } });
function fixture(request, status = 'pending') {
  return {
    protocol: request.protocol, provider: request.provider, binding: request.binding,
    providerReference: 'fixture-only-provider-session', status,
    liveness: status === 'verified' ? true : status === 'failed' ? false : null,
    faceMatch: status === 'verified' ? true : null,
    evidenceReferences: status === 'verified' ? [
      { kind: 'liveness', reference: 'fixture-liveness-report', sha256: 'e'.repeat(64) },
      { kind: 'face_match', reference: 'fixture-face-report', sha256: 'f'.repeat(64) },
    ] : status === 'failed' ? [
      { kind: 'liveness', reference: 'fixture-liveness-report', sha256: 'e'.repeat(64) },
    ] : [],
  };
}
function setup(overrides = {}) {
  const calls = [];
  const events = [];
  let time = Date.parse('2026-09-15T00:01:00.000Z');
  const provider = new VerificationProvider({
    config: { endpoint: 'https://gateway.example.test/verification', provider: 'fixture-gateway', ...overrides.config },
    now: () => time,
    audit: overrides.audit ?? (event => events.push(event)),
    credentialSupplier: overrides.credentialSupplier ?? (() => 'test-only-token'),
    sessionStore: overrides.sessionStore,
    fetch: async (url, options) => {
      const request = JSON.parse(options.body);
      calls.push({ url, options, request });
      return overrides.fetch ? overrides.fetch(request, options) : jsonResponse(fixture(request));
    },
  });
  return { provider, calls, events, advance: milliseconds => { time += milliseconds; } };
}
const rejects = (promise, code) => assert.rejects(promise, error => error instanceof VerificationError && error.code === code);

test('default has a typed not-configured error', async () => {
  await rejects(new VerificationProvider().createSession(binding(), context()), 'verification_not_configured');
  await rejects(new VerificationProvider().pollSession(randomUUID(), binding(), context()), 'verification_not_configured');
});

test('fixture pending then verified is bound, audited, isolated and terminal', async () => {
  const harness = setup({ fetch: request => jsonResponse(fixture(request, request.operation === 'create_session' ? 'pending' : 'verified')) });
  const input = binding();
  const first = await harness.provider.createSession(input, context());
  assert.equal(first.status, 'pending');
  input.revision = 99;
  first.binding.revision = 99;
  const result = await harness.provider.pollSession(first.binding.sessionId, binding(), context());
  assert.equal(result.status, 'verified');
  assert.equal(result.liveness, true);
  assert.equal(result.faceMatch, true);
  assert.equal(result.evidenceReferences.length, 2);
  result.status = 'failed';
  assert.equal((await harness.provider.pollSession(first.binding.sessionId, binding(), context())).status, 'verified');
  assert.equal(harness.calls.length, 2);
  assert.equal(harness.calls[0].url, 'https://gateway.example.test/verification');
  assert.equal(harness.calls[0].options.redirect, 'error');
  assert.equal(harness.calls[0].options.credentials, 'omit');
  assert.equal(harness.calls[0].options.headers.Authorization, 'Bearer test-only-token');
  assert.match(harness.calls[0].options.headers['Idempotency-Key'], /^create_session:/);
  assert.equal(harness.calls[1].request.providerReference, 'fixture-only-provider-session');
  assert.equal(harness.events[0].eventType, 'kyc.verification.create_session.requested');
  assert.ok(harness.events.every(event => event.correlationId && event.causationId && event.timestampUtc && event.bindingHash));
  assert.ok(!JSON.stringify(harness.events).includes('test-only-token'));
  assert.ok(!JSON.stringify(harness.events).includes('test-tenant'));
});

for (const endpoint of ['http://gateway.example.test', 'https://user:pass@gateway.example.test',
  'https://gateway.example.test/?next=evil', 'https://gateway.example.test/#fragment', 'https://127.0.0.1', 'https://[::1]', 'https://localhost']) {
  test(`reject configured unsafe endpoint ${endpoint}`, () => {
    assert.throws(() => setup({ config: { endpoint } }), { code: 'verification_invalid_config' });
  });
}

test('configured mode requires injected dependencies and validates hard bounds', () => {
  assert.throws(() => new VerificationProvider({ config: { endpoint: 'https://gateway.example.test', provider: 'test' } }),
    { code: 'verification_invalid_dependencies' });
  for (const config of [{ timeoutMs: 0 }, { maxResponseBytes: 2000000 }, { maxSessions: 0 }, { sessionTtlMs: 900001 }]) {
    assert.throws(() => setup({ config }), { code: 'verification_invalid_config' });
  }
});

for (const [name, mutate] of [
  ['browser success', input => { input.verified = true; }],
  ['caller URL', input => { input.endpoint = 'https://evil.example.test'; }],
  ['raw image', input => { input.evidence[0].photo = 'base64-raw-image'; }],
  ['URL evidence', input => { input.evidence[0].reference = 'https://evil.example.test/image'; }],
  ['missing consent', input => { delete input.consent; }],
  ['missing hash', input => { delete input.revisionHash; }],
  ['duplicate evidence', input => { input.evidence[1] = input.evidence[0]; }],
]) {
  test(`reject ${name} before fetch`, async () => {
    const harness = setup();
    const input = binding();
    mutate(input);
    await rejects(harness.provider.createSession(input, context()), 'verification_invalid_binding');
    assert.equal(harness.calls.length, 0);
    assert.equal(harness.events.at(-1).topic, 'korenet-compliance-errors');
  });
}

test('future consent and missing correlation are refused', async () => {
  const harness = setup();
  const input = binding();
  input.consent.acceptedAt = '2027-01-01T00:00:00.000Z';
  await rejects(harness.provider.createSession(input, context()), 'verification_invalid_consent');
  await rejects(harness.provider.createSession(binding(), {}), 'verification_invalid_context');
  assert.equal(harness.calls.length, 0);
});

test('poll trusts stored session and current server binding, never a client result', async () => {
  const harness = setup();
  const session = await harness.provider.createSession(binding(), context());
  for (const field of ['tenantId', 'caseId']) {
    await rejects(harness.provider.pollSession(session.binding.sessionId, { ...binding(), [field]: 'foreign' }, context()), 'verification_session_not_found');
  }
  for (const mutate of [input => { input.revision++; }, input => { input.revisionHash = 'f'.repeat(64); },
    input => { input.evidence[0].sha256 = 'f'.repeat(64); }, input => { input.consent.sha256 = 'f'.repeat(64); }]) {
    const input = binding();
    mutate(input);
    await rejects(harness.provider.pollSession(session.binding.sessionId, input, context()), 'verification_binding_changed');
  }
  await rejects(harness.provider.pollSession({ ...session, status: 'verified' }, binding(), context()), 'verification_session_not_found');
  assert.equal(harness.calls.length, 1);
});

for (const field of ['tenantId', 'caseId', 'revision', 'revisionHash', 'sessionId', 'expiresAt', 'evidence', 'consent']) {
  test(`provider cannot substitute binding ${field}`, async () => {
    const harness = setup({ fetch: request => {
      const result = fixture(request, 'verified');
      if (field === 'revision') result.binding.revision++;
      else if (field === 'expiresAt') result.binding.expiresAt = '2026-09-15T01:00:00.000Z';
      else if (field === 'sessionId') result.binding.sessionId = randomUUID();
      else if (field === 'revisionHash') result.binding.revisionHash = 'f'.repeat(64);
      else if (field === 'evidence') result.binding.evidence[0].sha256 = 'f'.repeat(64);
      else if (field === 'consent') result.binding.consent.sha256 = 'f'.repeat(64);
      else result.binding[field] = 'foreign';
      return jsonResponse(result);
    } });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_response_binding_mismatch');
  });
}

for (const [name, mutate] of [
  ['missing liveness', result => { delete result.liveness; }],
  ['false liveness', result => { result.liveness = false; }],
  ['missing face match', result => { delete result.faceMatch; }],
  ['string boolean', result => { result.faceMatch = 'true'; }],
  ['null face match', result => { result.faceMatch = null; }],
  ['missing references', result => { result.evidenceReferences = []; }],
  ['duplicate references', result => { result.evidenceReferences[1] = result.evidenceReferences[0]; }],
  ['missing provider reference', result => { delete result.providerReference; }],
  ['unknown status', result => { result.status = 'success'; }],
  ['extra raw result', result => { result.photo = 'raw'; }],
  ['pending with success', result => { result.status = 'pending'; }],
]) {
  test(`no verification from ${name}`, async () => {
    const harness = setup({ fetch: request => {
      const result = fixture(request, 'verified');
      mutate(result);
      return jsonResponse(result);
    } });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_invalid_response');
    assert.ok(!harness.events.some(event => event.eventType === 'kyc.verification.verified'));
  });
}

test('provider identity and provider reference cannot change', async () => {
  for (const field of ['provider', 'providerReference']) {
    const harness = setup({ fetch: request => {
      const result = fixture(request);
      if (request.operation === 'poll_session') result[field] = 'foreign';
      return jsonResponse(result);
    } });
    const first = await harness.provider.createSession(binding(), context());
    await rejects(harness.provider.pollSession(first.binding.sessionId, binding(), context()), 'verification_response_binding_mismatch');
  }
});

for (const status of ['pending', 'failed', 'unavailable']) {
  test(`preserve genuine provider ${status}`, async () => {
    const harness = setup({ fetch: request => jsonResponse(fixture(request, status)) });
    assert.equal((await harness.provider.createSession(binding(), context())).status, status);
  });
}

test('capacity, unique IDs and expiry are enforced', async () => {
  const harness = setup({ config: { maxSessions: 1, sessionTtlMs: 1000 } });
  const first = await harness.provider.createSession(binding(), context());
  await rejects(harness.provider.createSession(binding(), context()), 'verification_capacity_exceeded');
  harness.advance(1000);
  await rejects(harness.provider.pollSession(first.binding.sessionId, binding(), context()), 'verification_session_expired');
  const second = await harness.provider.createSession(binding(), context());
  assert.notEqual(first.binding.sessionId, second.binding.sessionId);
  await rejects(harness.provider.pollSession(first.binding.sessionId, binding(), context()), 'verification_session_not_found');
});

test('expiry during response cannot produce verified', async () => {
  const harness = setup({ config: { sessionTtlMs: 1000 }, fetch: request => {
    harness.advance(1000);
    return jsonResponse(fixture(request, 'verified'));
  } });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_session_expired');
  assert.ok(!harness.events.some(event => event.eventType === 'kyc.verification.verified'));
});

for (const [name, response, code] of [
  ['redirect', () => new Response(null, { status: 302, headers: { location: 'https://evil.example.test' } }), 'verification_redirect_refused'],
  ['HTTP error', () => new Response('private provider detail', { status: 500 }), 'verification_provider_unavailable'],
  ['wrong media type', () => new Response('{}'), 'verification_invalid_response'],
  ['malformed JSON', () => new Response('{', { headers: { 'content-type': 'application/json' } }), 'verification_invalid_response'],
  ['declared oversized', () => new Response('{}', { headers: { 'content-type': 'application/json', 'content-length': '9999999' } }), 'verification_response_too_large'],
  ['stream oversized', () => new Response('x'.repeat(65537), { headers: { 'content-type': 'application/json' } }), 'verification_response_too_large'],
]) {
  test(`refuse ${name}`, async () => {
    const harness = setup({ fetch: response });
    await rejects(harness.provider.createSession(binding(), context()), code);
    assert.ok(!JSON.stringify(harness.events).includes('private provider detail'));
  });
}

test('a fetch implementation that followed redirects is refused', async () => {
  for (const field of ['redirected', 'url']) {
    const harness = setup({ fetch: request => {
      const response = jsonResponse(fixture(request, 'verified'));
      Object.defineProperty(response, field, { value: field === 'redirected' ? true : 'https://evil.example.test' });
      return response;
    } });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_redirect_refused');
  }
});

test('credentials are bounded and sanitized before network', async () => {
  for (const credentialSupplier of [() => '', () => 'token\r\ninjection', () => { throw new Error('secret-token'); }]) {
    const harness = setup({ credentialSupplier });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_credentials_unavailable');
    assert.equal(harness.calls.length, 0);
    assert.ok(!JSON.stringify(harness.events).includes('secret-token'));
  }
});

test('timeouts bound credentials, fetch and response stream even if dependency ignores signal', async () => {
  for (const stage of ['credential', 'fetch', 'body']) {
    const never = () => new Promise(() => {});
    const harness = setup({ config: { timeoutMs: 20 },
      ...(stage === 'credential' ? { credentialSupplier: never } : {}),
      ...(stage === 'fetch' ? { fetch: never } : {}),
      ...(stage === 'body' ? { fetch: () => new Response(new ReadableStream({ start() {} }),
        { headers: { 'content-type': 'application/json' } }) } : {}),
    });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_timeout');
    if (harness.calls.length) assert.equal(harness.calls[0].options.signal.aborted, true);
  }
});

test('audit failure before dispatch prevents fetch; failure after response withholds result', async () => {
  for (const failAt of [1, 2]) {
    let count = 0;
    const harness = setup({ audit: () => { if (++count === failAt) throw new Error('private audit detail'); },
      fetch: request => jsonResponse(fixture(request, 'verified')) });
    await rejects(harness.provider.createSession(binding(), context()), 'verification_audit_failed');
    assert.equal(harness.calls.length, failAt - 1);
  }
  const stalled = setup({ config: { timeoutMs: 20 }, audit: () => new Promise(() => {}) });
  await rejects(stalled.provider.createSession(binding(), context()), 'verification_audit_failed');
  assert.equal(stalled.calls.length, 0);
});

test('uncertain create can be polled by its original ID without repeating creation', async () => {
  const harness = setup({ fetch: request => {
    if (request.operation === 'create_session') throw new Error('network failed with private detail');
    return jsonResponse(fixture(request));
  } });
  let sessionId;
  await assert.rejects(harness.provider.createSession(binding(), context()), error => {
    sessionId = error.sessionId;
    return error.code === 'verification_provider_unavailable' && error.outcome === 'unavailable';
  });
  assert.equal((await harness.provider.pollSession(sessionId, binding(), context())).status, 'pending');
  assert.equal(harness.calls[1].request.binding.sessionId, sessionId);
  assert.equal(harness.calls[1].request.providerReference, null);
  assert.ok(!JSON.stringify(harness.events).includes('private detail'));
});

test('completed failed checks also require evidence', async () => {
  const harness = setup({ fetch: request => {
    const result = fixture(request, 'failed');
    result.evidenceReferences = [];
    return jsonResponse(result);
  } });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_invalid_response');
});

test('concurrent polls cannot race different provider outcomes', async () => {
  let finishPoll;
  const harness = setup({ fetch: request => request.operation === 'create_session'
    ? jsonResponse(fixture(request))
    : new Promise(resolve => { finishPoll = () => resolve(jsonResponse(fixture(request, 'verified'))); }) });
  const first = await harness.provider.createSession(binding(), context());
  const pending = harness.provider.pollSession(first.binding.sessionId, binding(), context());
  await rejects(harness.provider.pollSession(first.binding.sessionId, binding(), context()), 'verification_session_busy');
  assert.equal(harness.calls.length, 2);
  finishPoll();
  assert.equal((await pending).status, 'verified');
});

test('stream byte limit overrides a false content length across chunks', async () => {
  const harness = setup({ config: { maxResponseBytes: 256 }, fetch: () => new Response(new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(128));
      controller.enqueue(new Uint8Array(129));
      controller.close();
    },
  }), { headers: { 'content-type': 'application/json', 'content-length': '1' } }) });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_response_too_large');
  assert.equal(harness.calls[0].options.signal.aborted, true);
});

test('invalid UTF-8 is rejected rather than silently replaced', async () => {
  const harness = setup({ fetch: () => new Response(new Uint8Array([0xff]),
    { headers: { 'content-type': 'application/json' } }) });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_invalid_response');
});

test('late credential completion after deadline cannot dispatch a request', async () => {
  let completeCredential;
  const harness = setup({ config: { timeoutMs: 20 }, credentialSupplier: () => new Promise(resolve => {
    completeCredential = resolve;
  }) });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_timeout');
  completeCredential('test-only-token');
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(harness.calls.length, 0);
});

test('native abort-aware fetch still reports timeout and no provider success', async () => {
  const harness = setup({ config: { timeoutMs: 20 }, fetch: (request, options) => new Promise((resolve, reject) => {
    options.signal.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')), { once: true });
  }) });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_timeout');
  assert.equal(harness.events.at(-1).code, 'verification_timeout');
});

test('expiry while awaiting result audit withholds success', async () => {
  const harness = setup({ config: { sessionTtlMs: 1000 },
    fetch: request => jsonResponse(fixture(request, 'verified')),
    audit: event => { if (event.eventType === 'kyc.verification.verified') harness.advance(1000); },
  });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_session_expired');
});

test('durable checkpoint resumes after restart using poll only and original expiry', async () => {
  const checkpoints = new Map();
  const sessionStore = { save: value => checkpoints.set(value.binding.sessionId, structuredClone(value)),
    load: id => checkpoints.get(id) };
  const first = setup({ sessionStore });
  const pending = await first.provider.createSession(binding(), context());
  const restarted = setup({ sessionStore, fetch: request => jsonResponse(fixture(request, 'verified')) });
  const result = await restarted.provider.pollSession(pending.binding.sessionId, binding(), context());
  assert.equal(result.status, 'verified');
  assert.equal(result.binding.expiresAt, pending.binding.expiresAt);
  assert.deepEqual(restarted.calls.map(call => call.request.operation), ['poll_session']);
  assert.equal(restarted.calls[0].request.providerReference, pending.providerReference);
});

test('checkpoint written before uncertain creation permits restart lookup without redispatch', async () => {
  let saved;
  const sessionStore = { save: value => { saved = value; }, load: () => saved };
  const first = setup({ sessionStore, fetch: () => { throw new Error('uncertain dispatch'); } });
  await rejects(first.provider.createSession(binding(), context()), 'verification_provider_unavailable');
  assert.ok(saved.binding.sessionId);
  assert.equal(saved.providerReference, null);
  const restarted = setup({ sessionStore });
  await restarted.provider.pollSession(saved.binding.sessionId, binding(), context());
  assert.deepEqual(restarted.calls.map(call => call.request.operation), ['poll_session']);
  assert.equal(restarted.calls[0].request.providerReference, null);
});

test('checkpoint write failure prevents gateway dispatch', async () => {
  const harness = setup({ sessionStore: { save: () => { throw new Error('disk unavailable'); }, load: () => null } });
  await rejects(harness.provider.createSession(binding(), context()), 'verification_checkpoint_unavailable');
  assert.equal(harness.calls.length, 0);
});

test('restored checkpoints reject changed evidence, provider, endpoint and expired sessions', async () => {
  let saved;
  const sessionStore = { save: value => { saved = value; }, load: () => saved };
  const initial = setup({ sessionStore });
  await initial.provider.createSession(binding(), context());
  const original = structuredClone(saved);
  for (const mutate of [value => { value.provider = 'other'; }, value => { value.endpoint = 'https://other.example.test/'; },
    value => { value.binding.evidence[0].sha256 = '0'.repeat(64); }, value => { value.binding.sessionId = randomUUID(); }]) {
    saved = structuredClone(original);
    mutate(saved);
    const restarted = setup({ sessionStore });
    await rejects(restarted.provider.pollSession(original.binding.sessionId, binding(), context()), 'verification_binding_changed');
    assert.equal(restarted.calls.length, 0);
  }
  saved = original;
  const expired = setup({ sessionStore });
  expired.advance(300000);
  await rejects(expired.provider.pollSession(original.binding.sessionId, binding(), context()), 'verification_session_expired');
  assert.equal(expired.calls.length, 0);
});

test('recovery through encrypted SQLite survives closing and reopening the store', async () => {
  const { Store } = await import('./store.mjs');
  const { createCase } = await import('./domain.mjs');
  const { mkdtempSync, rmSync, readFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const { randomBytes } = await import('node:crypto');
  const directory = mkdtempSync(join(tmpdir(), 'kyc-recovery-'));
  const path = join(directory, 'test.db');
  const key = randomBytes(32);
  let store = new Store(path, key, 30);
  const actor = { tenantId: 'test-tenant', subject: 'test-owner', roles: ['Kyc.Applicant'] };
  try {
    const record = createCase(actor, { fullName: 'FICTIONAL-RECOVERY', idNumber: '9001015678088' }, 'test-v1');
    const trusted = { ...binding(), caseId: record.id };
    record.status = 'submitted';
    record.biometric.binding = trusted;
    store.save(record, 'test.created', actor, randomUUID());
    const sessionStore = { save: value => store.saveVerificationSession(value), load: id => store.loadVerificationSession(id) };
    const first = setup({ sessionStore });
    const pending = await first.provider.createSession(trusted, context());
    store.close();
    assert.equal(readFileSync(path).includes(Buffer.from('fixture-only-provider-session')), false);
    store = new Store(path, key, 30);
    const checkpoint = store.findVerificationSession(record.id, trusted);
    assert.equal(checkpoint.binding.sessionId, pending.binding.sessionId);
    const restarted = setup({ sessionStore, fetch: request => jsonResponse(fixture(request, 'verified')) });
    const result = await restarted.provider.pollSession(checkpoint.binding.sessionId, trusted, context());
    assert.equal(result.status, 'verified');
    assert.deepEqual(restarted.calls.map(call => call.request.operation), ['poll_session']);
    assert.equal(store.findVerificationSession(record.id, { ...trusted, tenantId: 'other' }), null);
    const current = store.get(record.id);
    store.save({ ...current, status: 'withdrawn' }, 'test.withdrawn', actor, randomUUID(), current.revision);
    assert.equal(store.loadVerificationSession(checkpoint.binding.sessionId), null);
  } finally { store.close(); rmSync(directory, { recursive: true, force: true }); }
});