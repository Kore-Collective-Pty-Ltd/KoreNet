import { createHash, randomUUID } from 'node:crypto';
import { isIP } from 'node:net';
import { isDeepStrictEqual } from 'node:util';
import { z } from 'zod';

const protocol = 'korekyc.verification.v1';
const identifier = z.string().regex(/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/);
const hash = z.string().regex(/^[a-f0-9]{64}$/);
const timestamp = z.string().datetime();
const evidence = z.strictObject({
  kind: z.enum(['identity_front', 'selfie']), reference: identifier, sha256: hash,
});
const bindingSchema = z.strictObject({
  tenantId: identifier, caseId: identifier, revision: z.number().int().positive().safe(),
  revisionHash: hash,
  evidence: z.array(evidence).length(2).refine(items =>
    new Set(items.map(item => item.kind)).size === 2 &&
    new Set(items.map(item => item.reference)).size === 2),
  consent: z.strictObject({
    reference: identifier, sha256: hash, version: identifier, acceptedAt: timestamp,
  }),
});
const sessionBindingSchema = bindingSchema.extend({ sessionId: z.string().uuid(), expiresAt: timestamp });
const contextSchema = z.strictObject({ correlationId: z.string().uuid() });
const checkpointSchema = z.strictObject({
  provider: identifier, endpoint: z.string(), binding: sessionBindingSchema,
  providerReference: identifier.nullable(),
});
const responseSchema = z.strictObject({
  protocol: z.literal(protocol), provider: identifier, binding: sessionBindingSchema,
  providerReference: identifier,
  status: z.enum(['pending', 'verified', 'failed', 'unavailable']),
  liveness: z.boolean().nullable(), faceMatch: z.boolean().nullable(),
  evidenceReferences: z.array(z.strictObject({
    kind: z.enum(['liveness', 'face_match']), reference: identifier, sha256: hash,
  })).max(2),
}).superRefine((result, context) => {
  const kinds = new Set(result.evidenceReferences.map(item => item.kind));
  const references = new Set(result.evidenceReferences.map(item => item.reference));
  if (kinds.size !== result.evidenceReferences.length || references.size !== kinds.size ||
      (result.liveness !== null && !kinds.has('liveness')) ||
      (result.faceMatch !== null && !kinds.has('face_match')) ||
      (result.status === 'verified' && (result.liveness !== true || result.faceMatch !== true || kinds.size !== 2)) ||
      (result.status === 'failed' && result.liveness !== false && result.faceMatch !== false) ||
      (['pending', 'unavailable'].includes(result.status) && (result.liveness !== null || result.faceMatch !== null))) {
    context.addIssue({ code: 'custom', message: 'Inconsistent biometric result' });
  }
});
const configSchema = z.strictObject({
  endpoint: z.string().max(2048), provider: identifier,
  timeoutMs: z.number().int().min(10).max(30000).default(5000),
  maxResponseBytes: z.number().int().min(256).max(1048576).default(65536),
  sessionTtlMs: z.number().int().min(1000).max(900000).default(300000),
  maxSessions: z.number().int().min(1).max(10000).default(1000),
});

export class VerificationError extends Error {
  constructor(code, status = 503, sessionId) {
    super(code);
    this.name = 'VerificationError';
    this.code = code;
    this.status = status;
    this.outcome = 'unavailable';
    if (sessionId) this.sessionId = sessionId;
  }
}

function parse(schema, value, code, status = 422) {
  const parsed = schema.safeParse(value);
  if (!parsed.success) throw new VerificationError(code, status);
  return parsed.data;
}

async function bounded(action, timeoutMs, code) {
  const controller = new AbortController();
  let timer;
  try {
    return await Promise.race([
      Promise.resolve().then(() => action(controller.signal)),
      new Promise((resolve, reject) => {
        timer = setTimeout(() => {
          reject(new VerificationError(code));
          controller.abort();
        }, timeoutMs);
      }),
    ]);
  } catch (error) {
    controller.abort();
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

export class VerificationProvider {
  #config;
  #fetch;
  #credential;
  #audit;
  #now;
  #sessions = new Map();
  #sessionStore;

  constructor({ config, fetch: fetchImplementation, credentialSupplier, audit, sessionStore, now = Date.now } = {}) {
    this.#audit = audit;
    this.#now = now;
    if (config === undefined || config === null) return;
    this.#config = parse(configSchema, config, 'verification_invalid_config', 503);
    let endpoint;
    try { endpoint = new URL(this.#config.endpoint); }
    catch { throw new VerificationError('verification_invalid_config'); }
    if (endpoint.protocol !== 'https:' || endpoint.username || endpoint.password || endpoint.search || endpoint.hash ||
        isIP(endpoint.hostname.replace(/^\[|\]$/g, '')) || endpoint.hostname === 'localhost' ||
        endpoint.hostname.endsWith('.localhost')) {
      throw new VerificationError('verification_invalid_config');
    }
    this.#config.endpoint = endpoint.href;
    if ([fetchImplementation, credentialSupplier, audit, now].some(callback => typeof callback !== 'function')) {
      throw new VerificationError('verification_invalid_dependencies');
    }
    this.#fetch = fetchImplementation;
    this.#credential = credentialSupplier;
    if (sessionStore && (typeof sessionStore.save !== 'function' || typeof sessionStore.load !== 'function')) {
      throw new VerificationError('verification_invalid_dependencies');
    }
    this.#sessionStore = sessionStore;
  }

  #time() {
    const value = this.#now();
    if (!Number.isSafeInteger(value) || value < 0 || value > 8640000000000000 - 900000) {
      throw new VerificationError('verification_invalid_clock');
    }
    return value;
  }

  async #emit(eventType, correlationId, session, code) {
    if (typeof this.#audit !== 'function') throw new VerificationError('verification_audit_failed');
    const event = {
      eventType, correlationId, causationId: session?.binding.sessionId ?? correlationId,
      timestampUtc: new Date(this.#time()).toISOString(), source: 'korekyc.verification',
      severity: code ? 'HIGH' : 'INFO',
      ...(session ? { sessionId: session.binding.sessionId, bindingHash: session.bindingHash } : {}),
      ...(code ? { code, topic: 'korenet-compliance-errors' } : {}),
    };
    try {
      await bounded(signal => this.#audit(Object.freeze(event), { signal }),
        this.#config?.timeoutMs ?? 5000, 'verification_audit_failed');
    } catch { throw new VerificationError('verification_audit_failed', 503, session?.binding.sessionId); }
  }

  async #operation(context, action) {
    const correlationId = contextSchema.safeParse(context).success ? context.correlationId : randomUUID();
    try {
      if (!this.#config) throw new VerificationError('verification_not_configured');
      parse(contextSchema, context, 'verification_invalid_context');
      return await action(correlationId);
    } catch (error) {
      const failure = error instanceof VerificationError ? error : new VerificationError('verification_internal_error');
      if (typeof this.#audit === 'function' && failure.code !== 'verification_audit_failed') {
        await this.#emit('kyc.verification.error', correlationId, this.#sessions.get(failure.sessionId), failure.code);
      }
      throw failure;
    }
  }

  async createSession(binding, context) {
    return this.#operation(context, async correlationId => {
      const trustedBinding = parse(bindingSchema, binding, 'verification_invalid_binding');
      const now = this.#time();
      if (Date.parse(trustedBinding.consent.acceptedAt) > now) throw new VerificationError('verification_invalid_consent', 422);
      for (const [sessionId, session] of this.#sessions) {
        if (Date.parse(session.binding.expiresAt) <= now) this.#sessions.delete(sessionId);
      }
      if (this.#sessions.size >= this.#config.maxSessions) throw new VerificationError('verification_capacity_exceeded', 429);
      const sessionBinding = { ...trustedBinding, sessionId: randomUUID(), expiresAt: new Date(now + this.#config.sessionTtlMs).toISOString() };
      const session = {
        binding: sessionBinding, trustedBinding,
        bindingHash: createHash('sha256').update(JSON.stringify(sessionBinding)).digest('hex'),
        providerReference: null, result: null, busy: true,
      };
      this.#sessions.set(sessionBinding.sessionId, session);
      return this.#exchange('create_session', session, correlationId);
    });
  }

  async pollSession(sessionId, binding, context) {
    return this.#operation(context, async correlationId => {
      const trustedBinding = parse(bindingSchema, binding, 'verification_invalid_binding');
      let session = this.#sessions.get(sessionId);
      if (!session && this.#sessionStore) {
        const saved = await bounded(signal => this.#sessionStore.load(sessionId, { signal }),
          this.#config.timeoutMs, 'verification_checkpoint_unavailable');
        if (saved) {
          const checkpoint = parse(checkpointSchema, saved, 'verification_invalid_checkpoint', 503);
          const { sessionId: storedId, expiresAt, ...storedBinding } = checkpoint.binding;
          if (storedId !== sessionId || checkpoint.provider !== this.#config.provider || checkpoint.endpoint !== this.#config.endpoint ||
              !isDeepStrictEqual(storedBinding, trustedBinding)) throw new VerificationError('verification_binding_changed', 409);
          if (Date.parse(expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410, sessionId);
          session = this.#sessions.get(sessionId);
          if (!session) {
            for (const [existingId, existing] of this.#sessions) {
              if (Date.parse(existing.binding.expiresAt) <= this.#time()) this.#sessions.delete(existingId);
            }
            if (this.#sessions.size >= this.#config.maxSessions) throw new VerificationError('verification_capacity_exceeded', 429);
            session = { binding: checkpoint.binding, trustedBinding: storedBinding,
              bindingHash: createHash('sha256').update(JSON.stringify(checkpoint.binding)).digest('hex'),
              providerReference: checkpoint.providerReference, result: null, busy: false };
            this.#sessions.set(sessionId, session);
          }
        }
      }
      if (!session || session.trustedBinding.tenantId !== trustedBinding.tenantId ||
          session.trustedBinding.caseId !== trustedBinding.caseId) throw new VerificationError('verification_session_not_found', 404);
      if (!isDeepStrictEqual(session.trustedBinding, trustedBinding)) throw new VerificationError('verification_binding_changed', 409);
      if (Date.parse(session.binding.expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410, sessionId);
      if (session.busy) throw new VerificationError('verification_session_busy', 409, sessionId);
      session.busy = true;
      return this.#exchange('poll_session', session, correlationId);
    });
  }

  async #exchange(operation, session, correlationId) {
    try {
      await this.#checkpoint(session);
      await this.#emit(`kyc.verification.${operation}.requested`, correlationId, session);
      if (Date.parse(session.binding.expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410);
      const result = session.result && ['verified', 'failed'].includes(session.result.status)
        ? session.result : await this.#request(operation, session, correlationId);
      if (Date.parse(session.binding.expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410);
      await this.#emit(`kyc.verification.${result.status}`, correlationId, session);
      if (Date.parse(session.binding.expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410);
      session.providerReference = result.providerReference;
      session.result = result;
      await this.#checkpoint(session);
      if (Date.parse(session.binding.expiresAt) <= this.#time()) throw new VerificationError('verification_session_expired', 410);
      return structuredClone(result);
    } catch (error) {
      const failure = error instanceof VerificationError ? error : new VerificationError('verification_provider_unavailable');
      failure.sessionId = session.binding.sessionId;
      throw failure;
    } finally {
      session.busy = false;
    }
  }

  async #checkpoint(session) {
    if (!this.#sessionStore) return;
    const checkpoint = { provider: this.#config.provider, endpoint: this.#config.endpoint,
      binding: session.binding, providerReference: session.providerReference };
    try {
      await bounded(signal => this.#sessionStore.save(structuredClone(checkpoint), { signal }),
        this.#config.timeoutMs, 'verification_checkpoint_unavailable');
    } catch { throw new VerificationError('verification_checkpoint_unavailable', 503, session.binding.sessionId); }
  }

  async #request(operation, session, correlationId) {
    return bounded(async signal => {
      let token;
      try {
        token = await this.#credential({ provider: this.#config.provider, endpoint: this.#config.endpoint, signal });
      } catch { throw new VerificationError('verification_credentials_unavailable'); }
      signal.throwIfAborted();
      if (typeof token !== 'string' || !/^[A-Za-z0-9._~+\/-]+=*$/.test(token) || token.length > 8192) {
        throw new VerificationError('verification_credentials_unavailable');
      }
      const response = await this.#fetch(this.#config.endpoint, {
        method: 'POST', redirect: 'error', credentials: 'omit', cache: 'no-store', signal,
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json', Accept: 'application/json',
          'X-Correlation-ID': correlationId, 'Idempotency-Key': `${operation}:${session.binding.sessionId}` },
        body: JSON.stringify({ protocol, operation, provider: this.#config.provider,
          binding: session.binding, providerReference: session.providerReference }),
      });
      signal.throwIfAborted();
      if (response.redirected || (response.status >= 300 && response.status < 400) ||
          (response.url && response.url !== this.#config.endpoint)) throw new VerificationError('verification_redirect_refused');
      if (![200, 201, 202].includes(response.status)) throw new VerificationError('verification_provider_unavailable');
      if (!/^application\/json(?:\s*;|$)/i.test(response.headers.get('content-type') ?? '')) {
        throw new VerificationError('verification_invalid_response');
      }
      const length = response.headers.get('content-length');
      if (length !== null && (!/^\d+$/.test(length) || Number(length) > this.#config.maxResponseBytes)) {
        throw new VerificationError('verification_response_too_large');
      }
      if (!response.body?.getReader) throw new VerificationError('verification_invalid_response');
      const reader = response.body.getReader();
      const chunks = [];
      let size = 0;
      try {
        while (true) {
          const { done, value } = await reader.read();
          signal.throwIfAborted();
          if (done) break;
          size += value.byteLength;
          if (size > this.#config.maxResponseBytes) throw new VerificationError('verification_response_too_large');
          chunks.push(value);
        }
      } finally { reader.releaseLock(); }
      let json;
      try { json = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(Buffer.concat(chunks, size))); }
      catch { throw new VerificationError('verification_invalid_response'); }
      const result = parse(responseSchema, json, 'verification_invalid_response', 503);
      if (result.provider !== this.#config.provider || !isDeepStrictEqual(result.binding, session.binding) ||
          (session.providerReference !== null && result.providerReference !== session.providerReference)) {
        throw new VerificationError('verification_response_binding_mismatch');
      }
      return result;
    }, this.#config.timeoutMs, 'verification_timeout');
  }
}