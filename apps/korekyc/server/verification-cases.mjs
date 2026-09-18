import { createHash } from 'node:crypto';
import { authorizeCase, KycError, requireRole } from './domain.mjs';
import { VerificationProvider } from './verification.mjs';

const digest = value => createHash('sha256').update(JSON.stringify(value)).digest('hex');
const contentHash = record => digest({ profile: record.profile, evidence: record.evidence, consent: record.consent });

export function runtimeVerification(env, store, credential, fetchImplementation = fetch) {
  const settings = [env.KYC_VERIFICATION_ENDPOINT, env.KYC_VERIFICATION_PROVIDER, env.KYC_VERIFICATION_SCOPE];
  if (!settings.some(Boolean)) return null;
  if (!settings.every(Boolean) || !store || !/^https:\/\/[^\s]+\/\.default$|^api:\/\/[^\s]+\/\.default$/.test(settings[2])) {
    throw new KycError(503, 'verification_configuration_incomplete');
  }
  return new VerificationProvider({ config: { endpoint: settings[0], provider: settings[1] },
    fetch: fetchImplementation,
    credentialSupplier: async ({ signal }) => (await credential.getToken(settings[2], { abortSignal: signal }))?.token,
    sessionStore: { save: (checkpoint, { signal }) => { signal.throwIfAborted(); store.saveVerificationSession(checkpoint); },
      load: (sessionId, { signal }) => { signal.throwIfAborted(); return store.loadVerificationSession(sessionId); } },
    audit: async event => { store.audit(event.eventType, null, event.correlationId, null, event.code || null, event); },
  });
}

export class CaseVerification {
  #store;
  #provider;
  #active = new Set();

  constructor(store, provider) { this.#store = store; this.#provider = provider; }

  async run(id, actor, key, expectedRevision, correlationId, poll = false) {
    requireRole(actor, 'Kyc.Applicant');
    let record = this.#store.get(id);
    authorizeCase(record, actor, true);
    if (record.status !== 'submitted' || record.legalHold?.active) throw new KycError(409, 'verification_requires_submitted_case');
    if (this.#active.has(id)) throw new KycError(409, 'verification_in_progress');
    const keyHash = this.#store.hash(key);
    if (!poll && record.biometric.requestKeyHash === keyHash) return record;
    if (record.revision !== expectedRevision) throw new KycError(409, 'revision_conflict');
    if (!record.consent.biometricAcceptedAt) throw new KycError(403, 'biometric_consent_required');
    if (!poll && record.biometric.binding) throw new KycError(409, 'verification_already_requested');
    if (poll && !record.biometric.binding) throw new KycError(409, 'verification_session_unavailable');
    if (poll && record.biometric.binding.revisionHash !== contentHash(record)) throw new KycError(409, 'verification_binding_changed');
    if (poll && ['verified', 'failed'].includes(record.biometric.status)) {
      this.#store.audit('kyc.verification.stored_result_read', actor, correlationId, id);
      return record;
    }
    if (poll && !record.biometric.sessionId) {
      const checkpoint = this.#store.findVerificationSession(id, record.biometric.binding);
      if (!checkpoint) throw new KycError(409, 'verification_session_unavailable');
      record = { ...record, biometric: { ...record.biometric, sessionId: checkpoint.binding.sessionId } };
    }
    const evidence = ['identity_front', 'selfie'].map(kind => {
      const item = record.evidence.find(value => value.kind === kind);
      if (!item) throw new KycError(422, 'required_evidence_missing');
      return { kind, reference: item.id, sha256: item.sha256 };
    });
    const binding = poll ? record.biometric.binding : {
      tenantId: record.tenantId, caseId: record.id, revision: record.revision, revisionHash: contentHash(record), evidence,
      consent: { reference: `consent:${record.id}`, sha256: digest(record.consent), version: record.consent.version,
        acceptedAt: record.consent.biometricAcceptedAt },
    };
    this.#active.add(id);
    try {
      if (!poll) record = this.#store.save({ ...record, biometric: {
        status: 'pending', provider: null, liveness: null, faceMatch: null, binding,
        requestKeyHash: keyHash, sessionId: null,
      } }, 'kyc.verification.intent', actor, correlationId, record.revision);
      let result;
      try {
        result = poll
          ? await this.#provider.pollSession(record.biometric.sessionId, binding, { correlationId })
          : await this.#provider.createSession(binding, { correlationId });
      } catch (error) {
        const current = this.#store.get(id);
        if (current.revision === record.revision && current.status === 'submitted') {
          this.#store.save({ ...current, biometric: { ...record.biometric, status: 'unavailable',
            sessionId: error.sessionId || record.biometric.sessionId, liveness: null, faceMatch: null } },
          'kyc.verification.unavailable', actor, correlationId, current.revision);
        }
        throw error;
      }
      const current = this.#store.get(id);
      authorizeCase(current, actor, true);
      if (current.revision !== record.revision || current.status !== 'submitted' || contentHash(current) !== binding.revisionHash) {
        throw new KycError(409, 'verification_case_changed');
      }
      return this.#store.save({ ...current, biometric: {
        ...record.biometric, status: result.status, provider: result.provider,
        sessionId: result.binding.sessionId, expiresAt: result.binding.expiresAt,
        liveness: result.liveness, faceMatch: result.faceMatch, evidenceReferences: result.evidenceReferences,
        providerReference: result.providerReference, checkedAt: new Date().toISOString(),
      } }, `kyc.verification.${result.status}`, actor, correlationId, current.revision);
    } finally { this.#active.delete(id); }
  }
}