import { randomUUID } from 'node:crypto';

export class KycError extends Error {
  constructor(status, code) {
    super(code);
    this.status = status;
    this.code = code;
  }
}

export const evidenceKinds = ['identity_front', 'identity_back', 'address', 'selfie'];
export const editableStates = ['draft', 'changes_requested'];
export const caseStates = [...editableStates, 'submitted', 'approved', 'rejected', 'withdrawn'];

export function requireRole(actor, role) {
  if (!actor.roles.includes(role)) throw new KycError(403, 'role_required');
}

export function authorizeCase(record, actor, write = false) {
  if (!actor.roles.some(role => ['Kyc.Applicant', 'Kyc.Reviewer'].includes(role))) {
    throw new KycError(403, 'role_required');
  }
  if (record.tenantId !== actor.tenantId ||
      (record.ownerId !== actor.subject && (write || !actor.roles.includes('Kyc.Reviewer')))) {
    throw new KycError(404, 'case_not_found');
  }
}

export function requireEditable(record) {
  if (!editableStates.includes(record.status)) throw new KycError(409, 'case_not_editable');
  if (record.legalHold?.active) throw new KycError(409, 'case_on_hold');
}

export function withdrawCase(record, actor, now = new Date()) {
  requireRole(actor, 'Kyc.Applicant');
  authorizeCase(record, actor, true);
  if (![...editableStates, 'submitted'].includes(record.status)) throw new KycError(409, 'case_not_editable');
  return { ...record, status: 'withdrawn', consent: { ...record.consent, withdrawnAt: now.toISOString() },
    biometric: { status: 'not_verified', provider: null } };
}

export function holdCase(record, actor, active, reason, now = new Date()) {
  requireRole(actor, 'Kyc.Reviewer');
  authorizeCase(record, actor);
  if (record.ownerId === actor.subject) throw new KycError(403, 'self_review_forbidden');
  if (typeof active !== 'boolean' || typeof reason !== 'string' || reason.trim().length < 10 || reason.length > 1000) {
    throw new KycError(422, 'hold_reason_required');
  }
  return { ...record, legalHold: { active, reason: reason.trim(), reviewerId: actor.subject, updatedAt: now.toISOString() } };
}

export function createCase(actor, profile, consentVersion, now = new Date()) {
  requireRole(actor, 'Kyc.Applicant');
  if (!consentVersion) throw new KycError(409, 'privacy_notice_not_configured');
  return {
    id: randomUUID(), tenantId: actor.tenantId, ownerId: actor.subject,
    ownerUpn: actor.userPrincipal || null,
    profile: structuredClone(profile), status: 'draft', revision: 1, evidence: [],
    consent: { version: consentVersion, acceptedAt: now.toISOString() },
    biometric: { status: 'not_verified', provider: null },
    koreId: null, createdAt: now.toISOString(), updatedAt: now.toISOString(),
    decision: null,
  };
}

export function submitCase(record, actor) {
  requireRole(actor, 'Kyc.Applicant');
  authorizeCase(record, actor, true);
  requireEditable(record);
  const required = ['identity_front', 'address', 'selfie'];
  if (record.profile.documentType === 'identity_card') required.push('identity_back');
  if (required.some(kind => !record.evidence.some(item => item.kind === kind))) {
    throw new KycError(422, 'required_evidence_missing');
  }
  return { ...record, status: 'submitted', decision: null };
}

export function reviewCase(record, actor, decision, reason, now = new Date()) {
  requireRole(actor, 'Kyc.Reviewer');
  authorizeCase(record, actor);
  if (record.ownerId === actor.subject) throw new KycError(403, 'self_review_forbidden');
  if (record.status !== 'submitted') throw new KycError(409, 'case_not_submitted');
  if (!['approved', 'rejected', 'changes_requested'].includes(decision) ||
      typeof reason !== 'string' || reason.trim().length < 10 || reason.length > 1000) {
    throw new KycError(422, 'review_reason_required');
  }
  return {
    ...record, status: decision,
    decision: { outcome: decision, reason: reason.trim(), reviewerId: actor.subject,
      reviewedAt: now.toISOString(), scope: 'documentary_review_only' },
  };
}