import test from 'node:test';
import assert from 'node:assert/strict';
import { randomBytes, randomUUID } from 'node:crypto';
import { generateKeyPair, exportJWK, createLocalJWKSet, SignJWT } from 'jose';
import request from 'supertest';
import sharp from 'sharp';
import { Store } from './store.mjs';
import { createApp, createVerifier } from './app.mjs';
import { VerificationProvider } from './verification.mjs';
import { createCase } from './domain.mjs';
import { runtimeVerification } from './verification-cases.mjs';
import { Operations } from './operations.mjs';

const { publicKey, privateKey } = await generateKeyPair('RS256');
const config = { ready: true, issuer: 'https://identity.example.test', audience: 'test-kyc-api', tenantId: 'test-tenant',
  apiScope: 'Kyc.Access', noticeVersion: 'test-v1', origins: ['https://app.example.test'], retentionDays: 30 };
const verifier = createVerifier(config, createLocalJWKSet({ keys: [{ ...await exportJWK(publicKey), kid: 'test-key' }] }));
const token = (subject = 'applicant', roles = ['Kyc.Applicant'], claims = {}) =>
  new SignJWT({ tid: 'test-tenant', scp: 'Kyc.Access', roles, ...claims }).setProtectedHeader({ alg: 'RS256', kid: 'test-key' })
    .setSubject(subject).setIssuer(config.issuer).setAudience(config.audience).setIssuedAt().setExpirationTime('5m').sign(privateKey);
const input = { profile: { fullName: 'Fictional Test Applicant', dateOfBirth: '1990-01-01', country: 'ZA',
  address: 'Fictional address for automated tests', documentType: 'passport', idNumber: '9001015678088' },
consent: true, biometricConsent: true, noticeVersion: 'test-v1' };
const setup = () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  return { store, app: createApp({ config, store, verifyToken: verifier, log: () => {} }) };
};

test('unconfigured server and missing tokens cannot collect personal data', async () => {
  const app = createApp({ config: { ...config, ready: false }, store: null, log: () => {} });
  await request(app).post('/api/cases').send(input).expect(503);
  const ready = setup();
  try { await request(ready.app).post('/api/cases').send(input).expect(401); }
  finally { ready.store.close(); }
});

test('JWT verification rejects foreign tenants, app-only tokens and wrong audiences', async () => {
  await assert.rejects(verifier(await token('test', ['Kyc.Applicant'], { tid: 'other' })), { status: 403 });
  await assert.rejects(verifier(await token('test', ['Kyc.Applicant'], { idtyp: 'app' })), { status: 403 });
  await assert.rejects(verifier(await token('test', ['Kyc.Applicant'], { scp: '' })), { status: 403 });
  const invalid = await new SignJWT({ tid: 'test-tenant', scp: 'Kyc.Access' }).setProtectedHeader({ alg: 'RS256', kid: 'test-key' })
    .setIssuer(config.issuer).setAudience('wrong').setSubject('test').setIssuedAt().setExpirationTime('5m').sign(privateKey);
  await assert.rejects(verifier(invalid), { status: 401 });
});

test('image capture, persistence, review and retry work through authenticated HTTP', async () => {
  const { app, store } = setup();
  try {
    const applicant = await token();
    const reviewer = await token('reviewer', ['Kyc.Reviewer']);
    const headers = { Authorization: `Bearer ${applicant}`, 'Idempotency-Key': randomUUID() };
    const created = await request(app).post('/api/cases').set(headers).send(input).expect(201);
    let record = created.body;
    const duplicate = await request(app).post('/api/cases').set(headers).send(input).expect(201);
    assert.equal(duplicate.body.id, record.id);
    await request(app).get(`/api/cases/${record.id}`).auth(await token('other-user'), { type: 'bearer' }).expect(404);
    await request(app).post(`/api/cases/${record.id}/evidence/selfie`).auth(applicant, { type: 'bearer' })
      .set('If-Match', String(record.revision)).set('Content-Type', 'image/jpeg').send(Buffer.from('not an image')).expect(422);
    const image = await sharp({ create: { width: 640, height: 480, channels: 3, background: '#456789' } }).png().toBuffer();
    for (const kind of ['identity_front', 'address', 'selfie']) {
      const result = await request(app).post(`/api/cases/${record.id}/evidence/${kind}`).auth(applicant, { type: 'bearer' })
        .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision)).set('Content-Type', 'image/png').send(image).expect(200);
      record = result.body;
    }
    const storedImage = await request(app).get(`/api/cases/${record.id}/evidence/${record.evidence[0].id}`)
      .auth(reviewer, { type: 'bearer' }).expect(200);
    assert.equal(storedImage.headers['cache-control'], 'no-store');
    assert.equal(storedImage.headers['content-type'], 'image/jpeg');
    record = (await request(app).post(`/api/cases/${record.id}/submit`).auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision)).send({}).expect(200)).body;
    await request(app).post(`/api/cases/${record.id}/review`).auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision))
      .send({ decision: 'approved', reason: 'Reviewed supplied documents', documentaryReviewAcknowledged: true }).expect(403);
    record = (await request(app).post(`/api/cases/${record.id}/review`).auth(reviewer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision))
      .send({ decision: 'approved', reason: 'Reviewed supplied documents', documentaryReviewAcknowledged: true }).expect(200)).body;
    assert.equal(record.status, 'approved');
    assert.equal(record.biometric.status, 'not_verified');
    assert.equal(record.koreId, null);
    await request(app).post(`/api/cases/${record.id}/verify`).auth(applicant, { type: 'bearer' }).expect(503);
    assert.ok(store.pending().some(event => event.eventType === 'kyc.review.approved'));
  } finally { store.close(); }
});

test('HEIF decoding is blocked before metadata parsing and spoofed uploads store no evidence', async () => {
  const { app, store } = setup();
  try {
    const applicant = await token();
    const image = await sharp({ create: { width: 320, height: 240, channels: 3, background: '#456789' } })
      .avif({ effort: 0 }).toBuffer();
    await assert.rejects(sharp(image).metadata(), /unsupported image format|blocked/i);
    sharp.unblock({ operation: ['VipsForeignLoadHeif'] });
    try { assert.equal((await sharp(image).metadata()).format, 'heif'); }
    finally { sharp.block({ operation: ['VipsForeignLoadHeif'] }); }
    const created = await request(app).post('/api/cases').auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).send(input).expect(201);
    const record = created.body;
    const rejected = await request(app).post(`/api/cases/${record.id}/evidence/selfie`)
      .auth(applicant, { type: 'bearer' }).set('Idempotency-Key', randomUUID())
      .set('If-Match', String(record.revision)).set('Content-Type', 'image/jpeg').send(image).expect(422);
    assert.equal(rejected.body.code, 'invalid_image');
    const unchanged = await request(app).get(`/api/cases/${record.id}`).auth(applicant, { type: 'bearer' }).expect(200);
    assert.equal(unchanged.body.revision, record.revision);
    assert.deepEqual(unchanged.body.evidence, []);
  } finally { store.close(); }
});

test('consent, origin and unexpected profile fields are validated', async () => {
  const { app, store } = setup();
  try {
    const auth = await token();
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' }).send({ ...input, biometricConsent: false }).expect(422);
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' }).send({ ...input, noticeVersion: 'old' }).expect(409);
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' }).set('Origin', 'https://evil.example.test').send(input).expect(403);
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' }).send({ ...input, profile: { ...input.profile, biometricVerified: true } }).expect(422);
  } finally { store.close(); }
});

test('identity number is required and validated per country', async () => {
  const { app, store } = setup();
  try {
    const auth = await token();
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' })
      .send({ ...input, profile: { ...input.profile, idNumber: undefined } }).expect(422);
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' })
      .send({ ...input, profile: { ...input.profile, idNumber: '9001015678089' } }).expect(422); // bad Luhn
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' })
      .send({ ...input, profile: { ...input.profile, idNumber: '9013015678088' } }).expect(422); // month 13
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' })
      .send({ ...input, profile: { ...input.profile, idNumber: 'A04567X' } }).expect(422); // ZA must be digits
    await request(app).post('/api/cases').auth(auth, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID())
      .send({ ...input, profile: { ...input.profile, country: 'GB', idNumber: 'A04567X' } }).expect(201);
  } finally { store.close(); }
});

test('case API binds provider outcomes, rejects browser success and dispatches creation once', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  const actor = { subject: 'applicant', tenantId: 'test-tenant', roles: ['Kyc.Applicant'] };
  let calls = 0;
  const provider = new VerificationProvider({ config: { endpoint: 'https://gateway.example.test/', provider: 'test-provider' },
    credentialSupplier: async () => 'isolated-test-token', audit: async () => {},
    fetch: async (_url, options) => {
      calls++;
      const payload = JSON.parse(options.body);
      const verified = payload.operation === 'poll_session';
      return new Response(JSON.stringify({ protocol: payload.protocol, provider: payload.provider, binding: payload.binding,
        providerReference: 'test-provider-reference', status: verified ? 'verified' : 'pending',
        liveness: verified ? true : null, faceMatch: verified ? true : null,
        evidenceReferences: verified ? ['liveness', 'face_match'].map(kind => ({ kind, reference: `test-${kind}`, sha256: 'a'.repeat(64) })) : [],
      }), { headers: { 'content-type': 'application/json' } });
    } });
  const app = createApp({ config, store, verifyToken: verifier, verificationProvider: provider, log: () => {} });
  try {
    const draft = createCase(actor, input.profile, config.noticeVersion);
    draft.consent.biometricAcceptedAt = draft.consent.acceptedAt;
    draft.status = 'submitted';
    draft.evidence = ['identity_front', 'selfie'].map(kind => ({ id: randomUUID(), kind, sha256: 'b'.repeat(64) }));
    const record = store.save(draft, 'test.created', actor, randomUUID());
    const bearer = await token();
    const headers = { Authorization: `Bearer ${bearer}`, 'Idempotency-Key': randomUUID(), 'If-Match': String(record.revision) };
    await request(app).post(`/api/cases/${record.id}/verify`).set(headers).send({ verified: true }).expect(422);
    await request(app).post(`/api/cases/${record.id}/verify`).set(headers).auth(await token('stranger'), { type: 'bearer' }).send({}).expect(404);
    const pending = (await request(app).post(`/api/cases/${record.id}/verify`).set(headers).send({}).expect(200)).body;
    assert.equal(pending.biometric.status, 'pending');
    assert.equal(pending.biometric.binding, undefined);
    await request(app).post(`/api/cases/${record.id}/verify`).set(headers).send({}).expect(200);
    assert.equal(calls, 1);
    const result = (await request(app).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .set('If-Match', String(pending.revision)).send({}).expect(200)).body;
    assert.equal(result.biometric.status, 'verified');
    assert.equal(result.status, 'submitted');
    assert.equal(result.koreId, null);
    assert.ok(store.history(record.id).some(event => event.eventType === 'kyc.verification.verified'));
    const restarted = createApp({ config, store, verifyToken: verifier,
      verificationProvider: new VerificationProvider(), log: () => {} });
    const repeated = (await request(restarted).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .set('If-Match', String(result.revision)).send({}).expect(200)).body;
    assert.deepEqual(repeated, result);
    assert.equal(calls, 2);
    assert.equal(store.history(record.id).at(-1).eventType, 'kyc.verification.stored_result_read');
    await request(restarted).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .set('If-Match', String(pending.revision)).send({}).expect(409);
    await request(restarted).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .auth(await token('other-applicant'), { type: 'bearer' })
      .set('If-Match', String(result.revision)).send({}).expect(404);
    const failed = store.save({ ...store.get(record.id), biometric: { ...store.get(record.id).biometric,
      status: 'failed', liveness: false } }, 'test.provider_failed', actor, randomUUID(), result.revision);
    const failedReplay = (await request(restarted).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .set('If-Match', String(failed.revision)).send({}).expect(200)).body;
    assert.equal(failedReplay.biometric.status, 'failed');
    assert.equal(failedReplay.biometric.checkedAt, result.biometric.checkedAt);
    const changed = store.save({ ...failed, profile: { ...failed.profile, address: 'Changed fictional test address' } },
      'test.profile_changed', actor, randomUUID(), failed.revision);
    const refused = await request(restarted).post(`/api/cases/${record.id}/verify/poll`).set(headers)
      .set('If-Match', String(changed.revision)).send({}).expect(409);
    assert.equal(refused.body.code, 'verification_binding_changed');
    assert.equal(store.get(record.id).biometric.status, 'failed');
  } finally { store.close(); }
});

test('runtime provider is opt-in and partial configuration fails closed', () => {
  assert.equal(runtimeVerification({}, null, null), null);
  assert.throws(() => runtimeVerification({ KYC_VERIFICATION_ENDPOINT: 'https://gateway.example.test' }, null, null), { status: 503 });
});

test('HTTP lifecycle supports holds, release, deletion receipts and submitted withdrawal', async () => {
  const { app, store } = setup();
  try {
    const applicant = await token();
    const reviewer = await token('reviewer', ['Kyc.Reviewer']);
    let record = (await request(app).post('/api/cases').auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).send(input).expect(201)).body;
    const hold = (active, revision) => request(app).patch(`/api/cases/${record.id}/legal-hold`)
      .auth(reviewer, { type: 'bearer' }).set('Idempotency-Key', randomUUID()).set('If-Match', String(revision))
      .send({ active, reason: 'Fictional legal retention test' });
    const held = (await hold(true, record.revision).expect(200)).body;
    await request(app).delete(`/api/cases/${record.id}`).auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(held.revision)).send({}).expect(409);
    const released = (await hold(false, held.revision).expect(200)).body;
    const deletionHeaders = { Authorization: `Bearer ${applicant}`, 'Idempotency-Key': randomUUID(), 'If-Match': String(released.revision) };
    await request(app).delete(`/api/cases/${record.id}`).set(deletionHeaders).send({}).expect(204);
    await request(app).delete(`/api/cases/${record.id}`).set(deletionHeaders).send({}).expect(204);
    await request(app).get(`/api/cases/${record.id}`).auth(applicant, { type: 'bearer' }).expect(404);
    record = (await request(app).post('/api/cases').auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).send(input).expect(201)).body;
    const stored = store.get(record.id);
    const submitted = store.save({ ...stored, status: 'submitted' }, 'test.submitted',
      { subject: 'applicant', tenantId: 'test-tenant' }, randomUUID(), record.revision);
    const withdrawn = (await request(app).post(`/api/cases/${record.id}/withdraw`).auth(applicant, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(submitted.revision))
      .send({ reason: 'Applicant requests withdrawal' }).expect(200)).body;
    assert.equal(withdrawn.status, 'withdrawn');
    assert.equal(withdrawn.consent.withdrawalReason, 'Applicant requests withdrawal');
    const page = (await request(app).get('/api/cases/page?status=withdrawn&limit=1').auth(applicant, { type: 'bearer' }).expect(200)).body;
    assert.equal(page.items[0].id, record.id);
  } finally { store.close(); }
});

test('withdrawal during an in-flight provider response prevents verified result persistence', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  const actor = { subject: 'applicant', tenantId: 'test-tenant', roles: ['Kyc.Applicant'] };
  let releaseResponse;
  let markDispatched;
  const dispatched = new Promise(resolve => { markDispatched = resolve; });
  const responseReady = new Promise(resolve => { releaseResponse = resolve; });
  const provider = new VerificationProvider({ config: { endpoint: 'https://gateway.example.test/', provider: 'test-provider' },
    credentialSupplier: async () => 'isolated-test-token', audit: async () => {},
    fetch: async (_url, options) => {
      const payload = JSON.parse(options.body);
      markDispatched();
      await responseReady;
      return new Response(JSON.stringify({ protocol: payload.protocol, provider: payload.provider, binding: payload.binding,
        providerReference: 'test-withdrawal-reference', status: 'verified', liveness: true, faceMatch: true,
        evidenceReferences: ['liveness', 'face_match'].map(kind => ({ kind, reference: `test-${kind}`, sha256: 'a'.repeat(64) })),
      }), { headers: { 'content-type': 'application/json' } });
    } });
  const app = createApp({ config, store, verifyToken: verifier, verificationProvider: provider, log: () => {} });
  let inFlight;
  try {
    const draft = createCase(actor, input.profile, config.noticeVersion);
    draft.consent.biometricAcceptedAt = draft.consent.acceptedAt;
    draft.status = 'submitted';
    draft.evidence = ['identity_front', 'selfie'].map(kind => ({ id: randomUUID(), kind, sha256: 'b'.repeat(64) }));
    const record = store.save(draft, 'test.created', actor, randomUUID());
    const bearer = await token();
    inFlight = request(app).post(`/api/cases/${record.id}/verify`).auth(bearer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision)).send({}).then(response => response);
    await dispatched;
    const pending = store.get(record.id);
    await request(app).post(`/api/cases/${record.id}/verify`).auth(bearer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(pending.revision)).send({}).expect(409);
    const withdrawn = (await request(app).post(`/api/cases/${record.id}/withdraw`).auth(bearer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(pending.revision))
      .send({ reason: 'Fictional withdrawal during verification' }).expect(200)).body;
    releaseResponse();
    const result = await inFlight;
    assert.equal(result.status, 409);
    assert.equal(result.body.code, 'verification_case_changed');
    assert.equal(store.get(record.id).status, 'withdrawn');
    assert.equal(store.get(record.id).revision, withdrawn.revision);
    assert.equal(store.get(record.id).biometric.status, 'not_verified');
    assert.equal(store.history(record.id).some(event => event.eventType === 'kyc.verification.verified'), false);
  } finally {
    releaseResponse();
    if (inFlight) await inFlight;
    store.close();
  }
});

test('OMEGA_FULL operations are reviewer-only and readiness requires observed delivery and authentication', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  const operations = new Operations({ store, publish: async () => {} });
  const app = createApp({ config, store, verifyToken: verifier, operations, log: () => {} });
  try {
    await request(app).get('/health/live').expect(200);
    await request(app).get('/health/ready').expect(503);
    await operations.runOnce();
    await request(app).get('/health/ready').expect(503);
    await request(app).get('/api/operations').auth(await token(), { type: 'bearer' }).expect(403);
    const response = await request(app).get('/api/operations').auth(await token('reviewer', ['Kyc.Reviewer']), { type: 'bearer' }).expect(200);
    assert.equal(response.body.mode, 'OMEGA_FULL');
    assert.equal(response.body.contract.executionMode, 'human-rbac-and-bpm');
    assert.ok(response.body.downstreamConsumers.every(item => item.state === 'UNKNOWN'));
    const readiness = await request(app).get('/readyz').expect(200);
    assert.equal(readiness.body.biometricProviderAcceptance, 'UNKNOWN');
    assert.equal(readiness.headers['cache-control'], 'no-store');
  } finally { store.close(); }
});

test('traffic readiness admits first login and idle users without weakening acceptance or API auth', async () => {
  let now = Date.now();
  const store = new Store(':memory:', randomBytes(32), 30);
  const operations = new Operations({ store, publish: async () => {}, now: () => now });
  const app = createApp({ config, store, verifyToken: verifier, operations, log: () => {} });
  try {
    await request(app).get('/health/traffic').expect(503);
    await operations.runOnce();
    const traffic = await request(app).get('/health/traffic').expect(200);
    assert.equal(traffic.body.scope, 'traffic-storage-audit');
    assert.equal(traffic.body.productionAcceptance, 'NOT_EVALUATED');
    assert.equal(traffic.headers['cache-control'], 'no-store');
    await request(app).get('/readyz').expect(503);
    await request(app).get('/api/session').expect(401);
    await request(app).get('/api/session').auth(await token(), { type: 'bearer' }).expect(200);
    await request(app).get('/readyz').expect(200);
    now += 120000;
    await request(app).get('/health/traffic').expect(503);
    await operations.runOnce();
    await request(app).get('/health/traffic').expect(200);
    await request(app).get('/readyz').expect(503);
  } finally { store.close(); }
});

test('traffic readiness rejects missing configuration, verifier, storage and failed audit delivery', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  let failDelivery = false;
  const operations = new Operations({ store, publish: async () => { if (failDelivery) throw new Error('synthetic-delivery-failure'); } });
  try {
    await operations.runOnce();
    for (const options of [{ config: { ...config, ready: false }, store, verifyToken: verifier },
      { config, store, verifyToken: null }, { config, store: null, verifyToken: verifier }]) {
      await request(createApp({ ...options, operations, log: () => {} })).get('/health/traffic').expect(503);
    }
    failDelivery = true;
    await operations.runOnce();
    const app = createApp({ config, store, verifyToken: verifier, operations, log: () => {} });
    const failed = await request(app).get('/health/traffic').expect(503);
    assert.equal(failed.body.checks.delivery, 'FAIL');
  } finally { store.close(); }
});

test('runtime API recovers a missing case session ID from its encrypted checkpoint using poll only', async () => {
  const store = new Store(':memory:', randomBytes(32), 30);
  const actor = { subject: 'applicant', tenantId: 'test-tenant', roles: ['Kyc.Applicant'] };
  const env = { KYC_VERIFICATION_ENDPOINT: 'https://gateway.example.test/', KYC_VERIFICATION_PROVIDER: 'test-provider',
    KYC_VERIFICATION_SCOPE: 'api://test-gateway/.default' };
  const credential = { getToken: async () => ({ token: 'isolated-test-token' }) };
  const calls = [];
  const gateway = async (_url, options) => {
    const payload = JSON.parse(options.body);
    calls.push(payload.operation);
    const complete = payload.operation === 'poll_session';
    return new Response(JSON.stringify({ protocol: payload.protocol, provider: payload.provider, binding: payload.binding,
      providerReference: 'test-recovery-reference', status: complete ? 'verified' : 'pending',
      liveness: complete ? true : null, faceMatch: complete ? true : null,
      evidenceReferences: complete ? ['liveness', 'face_match'].map(kind => ({ kind, reference: `test-${kind}`, sha256: 'a'.repeat(64) })) : [],
    }), { headers: { 'content-type': 'application/json' } });
  };
  try {
    const draft = createCase(actor, input.profile, config.noticeVersion);
    draft.status = 'submitted';
    draft.consent.biometricAcceptedAt = draft.consent.acceptedAt;
    draft.evidence = ['identity_front', 'selfie'].map(kind => ({ id: randomUUID(), kind, sha256: 'b'.repeat(64) }));
    let record = store.save(draft, 'test.created', actor, randomUUID());
    const app = createApp({ config, store, verifyToken: verifier, verificationProvider: runtimeVerification(env, store, credential, gateway), log: () => {} });
    const bearer = await token();
    await request(app).post(`/api/cases/${record.id}/verify`).auth(bearer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision)).send({}).expect(200);
    record = store.get(record.id);
    const originalSession = record.biometric.sessionId;
    record = store.save({ ...record, biometric: { ...record.biometric, sessionId: null } }, 'test.crash_window', actor, randomUUID(), record.revision);
    const restarted = createApp({ config, store, verifyToken: verifier, verificationProvider: runtimeVerification(env, store, credential, gateway), log: () => {} });
    const recovered = (await request(restarted).post(`/api/cases/${record.id}/verify/poll`).auth(bearer, { type: 'bearer' })
      .set('Idempotency-Key', randomUUID()).set('If-Match', String(record.revision)).send({}).expect(200)).body;
    assert.equal(recovered.biometric.sessionId, originalSession);
    assert.equal(recovered.biometric.status, 'verified');
    assert.deepEqual(calls, ['create_session', 'poll_session']);
    assert.equal(store.get(record.id).status, 'submitted');
  } finally { store.close(); }
});