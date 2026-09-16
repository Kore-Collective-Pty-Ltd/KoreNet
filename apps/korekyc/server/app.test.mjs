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

const { publicKey, privateKey } = await generateKeyPair('RS256');
const config = { ready: true, issuer: 'https://identity.example.test', audience: 'test-kyc-api', tenantId: 'test-tenant',
  apiScope: 'Kyc.Access', noticeVersion: 'test-v1', origins: ['https://app.example.test'], retentionDays: 30 };
const verifier = createVerifier(config, createLocalJWKSet({ keys: [{ ...await exportJWK(publicKey), kid: 'test-key' }] }));
const token = (subject = 'applicant', roles = ['Kyc.Applicant'], claims = {}) =>
  new SignJWT({ tid: 'test-tenant', scp: 'Kyc.Access', roles, ...claims }).setProtectedHeader({ alg: 'RS256', kid: 'test-key' })
    .setSubject(subject).setIssuer(config.issuer).setAudience(config.audience).setIssuedAt().setExpirationTime('5m').sign(privateKey);
const input = { profile: { fullName: 'Fictional Test Applicant', dateOfBirth: '1990-01-01', country: 'ZA',
  address: 'Fictional address for automated tests', documentType: 'passport' },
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