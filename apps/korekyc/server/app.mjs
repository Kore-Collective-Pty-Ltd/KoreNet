import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import { rateLimit } from 'express-rate-limit';
import { createRemoteJWKSet, jwtVerify } from 'jose';
import { createHash, randomUUID } from 'node:crypto';
import sharp from 'sharp';
import { z } from 'zod';
import { VerificationError } from './verification.mjs';
import { CaseVerification } from './verification-cases.mjs';
import { Operations, integrationContract, operatingMode } from './operations.mjs';
import { authorizeCase, caseStates, createCase, evidenceKinds, KycError, requireEditable, requireRole,
  reviewCase, submitCase, withdrawCase } from './domain.mjs';

sharp.block({ operation: ['VipsForeignLoadHeif'] });

export function isValidSouthAfricanId(value) {
  if (!/^\d{13}$/.test(value)) return false;
  const month = Number(value.slice(2, 4));
  const day = Number(value.slice(4, 6));
  if (month < 1 || month > 12 || day < 1 || day > 31) return false;
  const date = new Date(Date.UTC(2000 + Number(value.slice(0, 2)), month - 1, day));
  const fallback = new Date(Date.UTC(1900 + Number(value.slice(0, 2)), month - 1, day));
  const calendarValid = (date.getUTCMonth() === month - 1 && date.getUTCDate() === day) ||
    (fallback.getUTCMonth() === month - 1 && fallback.getUTCDate() === day);
  if (!calendarValid) return false;
  let sum = 0;
  for (let index = 0; index < 13; index += 1) {
    let digit = Number(value[12 - index]);
    if (index % 2 === 1) { digit *= 2; if (digit > 9) digit -= 9; }
    sum += digit;
  }
  return sum % 10 === 0;
}

const profileSchema = z.object({
  fullName: z.string().trim().min(2).max(160),
  dateOfBirth: z.iso.date().refine(value => value < new Date().toISOString().slice(0, 10), 'invalid_birth_date'),
  country: z.string().regex(/^[A-Z]{2}$/),
  address: z.string().trim().min(10).max(500),
  documentType: z.enum(['passport', 'identity_card']),
  idNumber: z.string().trim().min(4).max(30).regex(/^[A-Za-z0-9][A-Za-z0-9 -]{3,29}$/, 'invalid_id_number'),
}).strict().superRefine((profile, context) => {
  if (profile.country === 'ZA' && !isValidSouthAfricanId(profile.idNumber)) {
    context.addIssue({ code: 'custom', path: ['idNumber'], message: 'invalid_sa_id_number' });
  }
});
const createSchema = z.object({ profile: profileSchema, consent: z.literal(true),
  biometricConsent: z.literal(true), noticeVersion: z.string().min(1).max(100) }).strict();

export function createVerifier(config, keySet = createRemoteJWKSet(new URL(config.jwksUri))) {
  return async token => {
    let payload;
    try {
      ({ payload } = await jwtVerify(token, keySet, {
        issuer: config.issuer, audience: config.audience, algorithms: ['RS256'],
        requiredClaims: ['exp', 'iat', 'sub', 'tid'], clockTolerance: 5,
      }));
    } catch { throw new KycError(401, 'unauthorized'); }
    if (payload.tid !== config.tenantId || payload.idtyp === 'app' ||
        typeof payload.scp !== 'string' || !payload.scp.split(' ').includes(config.apiScope)) {
      throw new KycError(403, 'delegated_access_required');
    }
    const roles = Array.isArray(payload.roles)
      ? payload.roles.filter(role => ['Kyc.Applicant', 'Kyc.Reviewer'].includes(role)) : [];
    if (!roles.length) throw new KycError(403, 'role_required');
    const userPrincipal = typeof payload.upn === 'string' && payload.upn ? payload.upn
      : typeof payload.preferred_username === 'string' && payload.preferred_username ? payload.preferred_username
        : typeof payload.email === 'string' ? payload.email : null;
    return { subject: payload.sub, tenantId: payload.tid, roles, userPrincipal };
  };
}

function view(record, actor) {
  const { tenantId, ownerId, ownerUpn, decision, legalHold, ...safe } = record;
  const { binding, requestKeyHash, ...biometric } = record.biometric;
  const safeDecision = decision ? { outcome: decision.outcome, reason: decision.reason,
    reviewedAt: decision.reviewedAt, scope: decision.scope } : null;
  return { ...safe, biometric, decision: safeDecision,
    ...(actor.roles.includes('Kyc.Reviewer') ? { ownerId, tenantId, ownerUpn: ownerUpn ?? null } : {}),
    legalHold: { active: Boolean(legalHold?.active), updatedAt: legalHold?.updatedAt ?? null },
    canReview: actor.roles.includes('Kyc.Reviewer') && ownerId !== actor.subject };
}

export function createApp({ config, store, verifyToken, verificationProvider = null, operations = new Operations({ store }), log = event => process.stdout.write(`${JSON.stringify(event)}\n`) }) {
  const app = express();
  const verification = verificationProvider && store ? new CaseVerification(store, verificationProvider) : null;
  app.disable('x-powered-by');
  app.set('trust proxy', 1);
  app.use(helmet({ contentSecurityPolicy: { directives: {
    'img-src': ["'self'", 'blob:', 'data:'], 'media-src': ["'self'", 'blob:'],
    'connect-src': ["'self'", ...(config.issuer ? [new URL(config.issuer).origin] : [])],
    'style-src': ["'self'"], 'script-src': ["'self'"], 'frame-ancestors': ["'none'"],
  } } }));
  app.use((req, res, next) => {
    req.correlationId = z.uuid().safeParse(req.get('X-Correlation-Id')).success
      ? req.get('X-Correlation-Id') : randomUUID();
    res.set('X-Correlation-Id', req.correlationId);
    res.set('Permissions-Policy', 'camera=(self), microphone=(), geolocation=()');
    next();
  });
  app.use(cors({ origin: (origin, callback) => callback(null, !origin || config.origins.includes(origin)),
    allowedHeaders: ['Authorization', 'Content-Type', 'Idempotency-Key', 'If-Match', 'X-Correlation-Id'],
    exposedHeaders: ['X-Correlation-Id'], maxAge: 600 }));
  app.use('/api', (req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });
  app.get(['/health', '/health/live'], (_req, res) => res.json({ status: 'live', service: 'korekyc', mode: operatingMode }));
  app.get('/health/traffic', (req, res) => {
    const status = operations.status();
    const configured = Boolean(config.ready && store && typeof verifyToken === 'function');
    const ready = configured && status.database === 'PASS' && status.delivery === 'PASS';
    res.set('Cache-Control', 'no-store').status(ready ? 200 : 503).json({
      ready, service: 'korekyc', scope: 'traffic-storage-audit', mode: operatingMode,
      correlationId: req.correlationId, configured,
      checks: { database: status.database, delivery: status.delivery },
      authenticationAcceptance: 'NOT_EVALUATED', productionAcceptance: 'NOT_EVALUATED',
    });
  });
  app.get(['/readyz', '/health/ready'], (req, res) => {
    const status = operations.status();
    const ready = Boolean(config.ready && status.database === 'PASS' && status.delivery === 'PASS' && status.authentication === 'PASS');
    res.set('Cache-Control', 'no-store').status(ready ? 200 : 503).json({
      ready, scope: 'storage-audit-recent-authentication', mode: operatingMode, correlationId: req.correlationId,
      configured: Boolean(config.ready && store), checks: { database: status.database, delivery: status.delivery, authentication: status.authentication },
      biometricProviderConfigured: Boolean(verification), biometricProviderAcceptance: 'UNKNOWN', downstreamDelivery: 'UNKNOWN',
    });
  });
  app.get('/api/config', (_req, res) => res.json({
    configured: Boolean(config.ready && store), authority: config.issuer || null,
    mode: operatingMode, deliveryProfile: 'OMEGAFINAL',
    clientId: config.clientId || null, scope: config.oidcScope || null,
    webRedirectUri: config.webRedirectUri || null, nativeRedirectUri: 'cloud.korenet.korekyc://callback',
    privacyNotice: config.privacyNotice || null, noticeVersion: config.noticeVersion || null,
    retentionDays: config.retentionDays || null, biometricVerification: verification ? 'configured_unverified' : 'not_configured',
    koreIdIntegration: 'not_configured', maxImageBytes: 8 * 1024 * 1024,
  }));
  app.use('/api', rateLimit({ windowMs: 60000, limit: 90, standardHeaders: 'draft-7', legacyHeaders: false,
    handler: (_req, _res, next) => next(new KycError(429, 'rate_limit_exceeded')) }));
  app.use('/api', async (req, _res, next) => {
    if (!config.ready || !store || !verifyToken) throw new KycError(503, 'module_not_configured');
    const origin = req.get('Origin');
    if (origin && !config.origins.includes(origin)) throw new KycError(403, 'origin_not_allowed');
    const authorization = req.get('Authorization') || '';
    if (!authorization.startsWith('Bearer ')) throw new KycError(401, 'unauthorized');
    req.actor = await verifyToken(authorization.slice(7));
    operations.observeAuthentication();
    store.purgeExpired();
    next();
  });
  app.use('/api', express.json({ limit: '16kb' }));
  app.get('/api/session', (req, res) => res.json({ roles: req.actor.roles }));
  app.get('/api/operations', (req, res) => {
    requireRole(req.actor, 'Kyc.Reviewer');
    res.json({ ...operations.status(), correlationId: req.correlationId, contract: integrationContract });
  });
  app.get('/api/cases', (req, res) => {
    const review = req.query.review === 'true';
    if (review) requireRole(req.actor, 'Kyc.Reviewer');
    res.json(store.list(req.actor, review).map(record => view(record, req.actor)));
  });
  app.get('/api/cases/page', (req, res) => {
    const query = z.object({ review: z.enum(['true', 'false']).optional(),
      limit: z.string().regex(/^[1-9]\d{0,2}$/).transform(Number).pipe(z.number().max(100)).optional(),
      cursor: z.string().min(1).max(2048).optional(), status: z.enum(caseStates).optional() }).strict().parse(req.query);
    const review = query.review === 'true';
    if (review) requireRole(req.actor, 'Kyc.Reviewer');
    const page = store.listPage(req.actor, { ...query, review });
    res.json({ items: page.items.map(record => view(record, req.actor)), nextCursor: page.nextCursor });
  });
  app.get('/api/cases/:id', (req, res) => {
    const record = store.get(req.params.id);
    authorizeCase(record, req.actor);
    res.json(view(record, req.actor));
  });

  const mutate = (req, operation, payload, action, replay) => {
    const key = z.uuid().parse(req.get('Idempotency-Key'));
    const fingerprint = createHash('sha256').update(JSON.stringify(payload)).digest('hex');
    return store.idempotent(req.actor, key, operation, fingerprint, action, replay);
  };
  const revision = req => z.coerce.number().int().positive().parse(req.get('If-Match'));
  const owned = req => {
    requireRole(req.actor, 'Kyc.Applicant');
    const record = store.get(req.params.id);
    authorizeCase(record, req.actor, true);
    return record;
  };

  app.post('/api/cases', (req, res) => {
    requireRole(req.actor, 'Kyc.Applicant');
    const input = createSchema.parse(req.body);
    if (input.noticeVersion !== config.noticeVersion) throw new KycError(409, 'privacy_notice_changed');
    const record = mutate(req, 'create', input, () => {
      const created = createCase(req.actor, input.profile, config.noticeVersion);
      created.consent.biometricAcceptedAt = new Date().toISOString();
      return store.save(created, 'kyc.case.created', req.actor, req.correlationId);
    });
    res.status(201).json(view(record, req.actor));
  });
  app.patch('/api/cases/:id', (req, res) => {
    owned(req);
    const input = profileSchema.parse(req.body);
    const expected = revision(req);
    const record = mutate(req, `profile:${req.params.id}`, { input, expected }, () => {
      const current = owned(req);
      requireEditable(current);
      return store.save({ ...current, profile: input, biometric: { status: 'not_verified', provider: null } },
        'kyc.profile.updated', req.actor, req.correlationId, expected);
    });
    res.json(view(record, req.actor));
  });
  app.post('/api/cases/:id/evidence/:kind', express.raw({ type: ['image/jpeg', 'image/png', 'image/webp'], limit: '8mb' }),
    async (req, res) => {
      const kind = z.enum(evidenceKinds).parse(req.params.kind);
      const expected = revision(req);
      const current = owned(req);
      requireEditable(current);
      if (!current.consent.biometricAcceptedAt) throw new KycError(403, 'biometric_consent_required');
      if (!Buffer.isBuffer(req.body) || !req.body.length) throw new KycError(415, 'image_required');
      const originalHash = createHash('sha256').update(req.body).digest('hex');
      let image;
      try {
        const metadata = await sharp(req.body, { limitInputPixels: 16000000 }).metadata();
        if (!['jpeg', 'png', 'webp'].includes(metadata.format) || (metadata.pages || 1) > 1 ||
            metadata.width < 320 || metadata.height < 240) throw new Error('invalid_image');
        image = await sharp(req.body, { limitInputPixels: 16000000 }).rotate()
          .resize({ width: 2400, height: 2400, fit: 'inside', withoutEnlargement: true })
          .jpeg({ quality: 90 }).toBuffer();
      } catch { throw new KycError(422, 'invalid_image'); }
      const record = mutate(req, `evidence:${current.id}:${kind}`, { originalHash, expected }, () => {
        const latest = owned(req);
        requireEditable(latest);
        const previous = latest.evidence.find(item => item.kind === kind);
        const item = { id: randomUUID(), kind, contentType: 'image/jpeg', bytes: image.length,
          sha256: createHash('sha256').update(image).digest('hex'), capturedAt: new Date().toISOString(),
          provenance: 'applicant_supplied', verificationStatus: 'not_verified' };
        if (previous) store.removeEvidence(latest.id, previous.id);
        store.putEvidence(latest.id, item.id, image);
        return store.save({ ...latest, evidence: [...latest.evidence.filter(value => value.kind !== kind), item],
          biometric: { status: 'not_verified', provider: null } },
        'kyc.evidence.received', req.actor, req.correlationId, expected);
      });
      res.json(view(record, req.actor));
    });
  app.get('/api/cases/:id/evidence/:evidenceId', (req, res) => {
    const record = store.get(req.params.id);
    authorizeCase(record, req.actor);
    if (!record.evidence.some(item => item.id === req.params.evidenceId)) throw new KycError(404, 'evidence_not_found');
    const bytes = store.getEvidence(record.id, req.params.evidenceId);
    store.audit('kyc.evidence.viewed', req.actor, req.correlationId, record.id);
    res.type('image/jpeg').set('Content-Disposition', 'inline; filename="evidence.jpg"').send(bytes);
  });
  app.post('/api/cases/:id/submit', (req, res) => {
    owned(req);
    const expected = revision(req);
    const record = mutate(req, `submit:${req.params.id}`, { expected }, () => {
      const current = owned(req);
      return store.save(submitCase(current, req.actor), 'kyc.case.submitted', req.actor, req.correlationId, expected);
    });
    res.json(view(record, req.actor));
  });
  app.post('/api/cases/:id/review', (req, res) => {
    requireRole(req.actor, 'Kyc.Reviewer');
    const target = store.get(req.params.id);
    authorizeCase(target, req.actor);
    if (target.ownerId === req.actor.subject) throw new KycError(403, 'self_review_forbidden');
    const input = z.object({ decision: z.enum(['approved', 'rejected', 'changes_requested']),
      reason: z.string().trim().min(10).max(1000), documentaryReviewAcknowledged: z.literal(true) }).strict().parse(req.body);
    const expected = revision(req);
    const record = mutate(req, `review:${req.params.id}`, { input, expected }, () => {
      const current = store.get(req.params.id);
      const saved = store.save(reviewCase(current, req.actor, input.decision, input.reason),
        `kyc.review.${input.decision}`, req.actor, req.correlationId, expected);
      store.emitDecision(saved, req.actor, req.correlationId);
      return saved;
    });
    res.json(view(record, req.actor));
  });
  app.post('/api/cases/:id/withdraw', (req, res) => {
    owned(req);
    const input = z.object({ reason: z.string().trim().min(10).max(1000).optional() }).strict().parse(req.body ?? {});
    const expected = revision(req);
    const record = mutate(req, `withdraw:${req.params.id}`, { input, expected }, () => {
      const withdrawn = withdrawCase(owned(req), req.actor);
      if (input.reason) withdrawn.consent.withdrawalReason = input.reason;
      const saved = store.save(withdrawn, 'kyc.case.withdrawn', req.actor, req.correlationId, expected);
      store.emitDecision(saved, req.actor, req.correlationId);
      return saved;
    });
    res.json(view(record, req.actor));
  });
  app.delete('/api/cases/:id', (req, res) => {
    requireRole(req.actor, 'Kyc.Applicant');
    z.object({}).strict().parse(req.body ?? {});
    const expected = revision(req);
    mutate(req, `delete:${req.params.id}`, { expected }, () =>
      store.deleteCase(req.params.id, req.actor, req.correlationId, expected));
    res.status(204).end();
  });
  const holdTarget = req => {
    requireRole(req.actor, 'Kyc.Reviewer');
    const target = store.holdTarget(req.params.id);
    authorizeCase(target, req.actor);
    if (target.ownerId === req.actor.subject) throw new KycError(403, 'self_review_forbidden');
    return target;
  };
  const holdView = target => ({ id: target.id, revision: target.revision, legalHold: target.legalHold });
  app.get('/api/cases/:id/legal-hold', (req, res) => res.json(holdView(holdTarget(req))));
  app.patch('/api/cases/:id/legal-hold', (req, res) => {
    holdTarget(req);
    const input = z.object({ active: z.boolean(), reason: z.string().trim().min(10).max(1000) }).strict().parse(req.body);
    const expected = revision(req);
    const record = mutate(req, `legal-hold:${req.params.id}`, { input, expected }, () =>
      store.setLegalHold(req.params.id, req.actor, input.active, input.reason, req.correlationId, expected),
    () => holdTarget(req));
    res.json(holdView(record));
  });
  app.get('/api/cases/:id/history', (req, res) => {
    const record = store.get(req.params.id);
    authorizeCase(record, req.actor);
    res.json(store.history(record.id).map(event => ({ id: event.id, eventType: event.eventType,
      timestampUtc: event.timestampUtc, correlationId: event.correlationId })));
  });
  const verifyCase = poll => async (req, res) => {
    owned(req);
    if (!verification) throw new KycError(503, 'biometric_provider_not_configured');
    z.object({}).strict().parse(req.body ?? {});
    const record = await verification.run(req.params.id, req.actor, z.uuid().parse(req.get('Idempotency-Key')),
      revision(req), req.correlationId, poll);
    res.json(view(record, req.actor));
  };
  app.post('/api/cases/:id/verify', verifyCase(false));
  app.post('/api/cases/:id/verify/poll', verifyCase(true));
  app.use('/api', (_req, _res, next) => next(new KycError(404, 'endpoint_not_found')));
  app.use((error, req, res, _next) => {
    const status = error instanceof z.ZodError ? 422 : error.status || 500;
    const code = error instanceof z.ZodError ? 'invalid_request' : error instanceof KycError || error instanceof VerificationError ? error.code
      : status === 413 ? 'image_too_large' : status === 400 ? 'invalid_request' : 'internal_error';
    const event = { correlationId: req.correlationId, severity: status >= 500 ? 'HIGH' : 'MEDIUM',
      timestamp: new Date().toISOString(), source: 'korekyc', code, status };
    log(event);
    if (store) {
      try { store.audit('kyc.request.failed', req.actor, req.correlationId, null, code); }
      catch { log({ ...event, severity: 'CRITICAL', code: 'audit_persistence_failed' }); }
    }
    res.status(status).json({ code, correlationId: req.correlationId });
  });
  return app;
}