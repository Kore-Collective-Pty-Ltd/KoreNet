import test from 'node:test';
import assert from 'node:assert/strict';
import { authorizeCase, createCase, holdCase, requireEditable, reviewCase, submitCase, withdrawCase } from './domain.mjs';

const applicant = { tenantId: 'test-tenant', subject: 'test-applicant', roles: ['Kyc.Applicant'] };
const reviewer = { ...applicant, subject: 'test-reviewer', roles: ['Kyc.Reviewer'] };
const profile = { fullName: 'Test Applicant', documentType: 'passport' };
const draft = () => createCase(applicant, profile, 'test-notice-v1');
const complete = () => ({ ...draft(), evidence: ['identity_front', 'address', 'selfie'].map(kind => ({ kind })) });

test('case creation requires an applicant role and configured notice', () => {
  assert.throws(() => createCase(reviewer, profile, 'v1'), { code: 'role_required' });
  assert.throws(() => createCase(applicant, profile, ''), { code: 'privacy_notice_not_configured' });
});

test('ownership and tenant boundaries fail closed', () => {
  const record = draft();
  assert.throws(() => authorizeCase(record, { ...reviewer, tenantId: 'other' }), { status: 404 });
  assert.throws(() => authorizeCase(record, { ...applicant, subject: 'other' }), { status: 404 });
  assert.throws(() => authorizeCase(record, reviewer, true), { status: 404 });
  assert.doesNotThrow(() => authorizeCase(record, reviewer));
});

test('submission requires evidence, including reverse side of an identity card', () => {
  assert.throws(() => submitCase(draft(), applicant), { code: 'required_evidence_missing' });
  const record = complete();
  assert.equal(submitCase(record, applicant).status, 'submitted');
  record.profile.documentType = 'identity_card';
  assert.throws(() => submitCase(record, applicant), { code: 'required_evidence_missing' });
});

test('maker cannot approve own case and a reviewer cannot review drafts', () => {
  assert.throws(() => reviewCase(draft(), reviewer, 'approved', 'Documentary review completed'), { code: 'case_not_submitted' });
  assert.throws(() => reviewCase(submitCase(complete(), applicant),
    { ...applicant, roles: ['Kyc.Applicant', 'Kyc.Reviewer'] }, 'approved', 'Documentary review completed'),
  { code: 'self_review_forbidden' });
});

test('manual approval never certifies biometrics or issues a KoreID', () => {
  const result = reviewCase(submitCase(complete(), applicant), reviewer, 'approved', 'Documentary review completed');
  assert.equal(result.biometric.status, 'not_verified');
  assert.equal(result.koreId, null);
  assert.equal(result.decision.scope, 'documentary_review_only');
  assert.throws(() => submitCase(result, applicant), { code: 'case_not_editable' });
});

test('requested changes allow resubmission but rejection does not', () => {
  const submitted = submitCase(complete(), applicant);
  const returned = reviewCase(submitted, reviewer, 'changes_requested', 'Please replace the address document');
  assert.equal(submitCase(returned, applicant).status, 'submitted');
  assert.throws(() => submitCase(reviewCase(submitted, reviewer, 'rejected', 'Document could not be validated'), applicant), { status: 409 });
});

test('withdrawal is owner-only and closes active cases without removing legal holds', () => {
  assert.throws(() => withdrawCase(draft(), reviewer), { code: 'role_required' });
  assert.throws(() => withdrawCase(draft(), { ...applicant, subject: 'other' }), { status: 404 });
  for (const status of ['draft', 'changes_requested', 'submitted']) {
    const result = withdrawCase({ ...draft(), status, legalHold: { active: true } }, applicant);
    assert.equal(result.status, 'withdrawn');
    assert.ok(result.consent.withdrawnAt);
    assert.equal(result.legalHold.active, true);
    assert.throws(() => submitCase(result, applicant), { code: 'case_not_editable' });
  }
  for (const status of ['approved', 'rejected', 'withdrawn']) {
    assert.throws(() => withdrawCase({ ...draft(), status }, applicant), { code: 'case_not_editable' });
  }
});

test('legal holds require an independent same-tenant reviewer and do not grant access', () => {
  assert.throws(() => holdCase(draft(), applicant, true, 'Retention needed for review'), { code: 'role_required' });
  assert.throws(() => holdCase(draft(), { ...reviewer, tenantId: 'other' }, true, 'Retention needed for review'), { status: 404 });
  assert.throws(() => holdCase(draft(), { ...reviewer, subject: applicant.subject }, true, 'Retention needed for review'), { code: 'self_review_forbidden' });
  assert.throws(() => holdCase(draft(), reviewer, true, 'short'), { code: 'hold_reason_required' });
  const held = holdCase(draft(), reviewer, true, 'Retention needed for review');
  assert.throws(() => requireEditable(held), { code: 'case_on_hold' });
  assert.throws(() => authorizeCase(held, { ...applicant, subject: 'other' }), { status: 404 });
  assert.throws(() => authorizeCase(held, { ...applicant, roles: [] }), { status: 403 });
  assert.equal(holdCase(held, reviewer, false, 'Retention requirement ended').legalHold.active, false);
});