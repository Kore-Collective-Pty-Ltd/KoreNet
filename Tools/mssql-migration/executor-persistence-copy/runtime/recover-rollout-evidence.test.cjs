const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { assessArchivedRollout, CLUSTER, TENANT, RUNBOOK } = require('./recover-rollout-evidence.cjs');
function fixture() {
  const correlationId = '5a816d17-9c9f-4640-ac87-9504038dfb3a';
  const job = 'executor-rollout-5a816d17-9c9';
  const target = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
  const result = JSON.stringify({ result: { script: { stdoutTail: `job=${job}\ntargetImage=${target}` } } });
  const row = { tenant_id: TENANT, runbook_id: RUNBOOK, correlation_id: correlationId, phase: 'ACCEPTED',
    parameters_sha256: 'b'.repeat(64), result, result_sha256: createHash('sha256').update(result).digest('hex'),
    created_at_utc: '2026-10-14T07:17:50.852930Z', accepted_at_utc: '2026-10-14T07:17:52.513414Z' };
  const scope = { resourceId: CLUSTER, namespace: 'korenet-copilot', controllerName: job, podName: `${job}-worker` };
  const log = { ...scope, containerName: 'rollout', verifiedImage: target, rawLineSha256: 'c'.repeat(64),
    observedAtUtc: '2026-10-14T07:19:55Z' };
  const pod = { ...scope, podUid: '16f6fcc8-ee0e-4f71-9865-513e5c036c85', podStatus: 'Succeeded',
    containerStatus: 'terminated', containerStatusReason: 'Completed', observedAtUtc: '2026-10-14T07:20:00Z' };
  return { row, log, pod };
}
test('matching independent archive sources create only a reviewable observation, never a phase update', () => {
  const { row, log, pod } = fixture();
  const result = assessArchivedRollout(row, [log], [pod]);
  assert.equal(result.status, 'REVIEWABLE_COMPLETION_EVIDENCE_NOT_APPLIED');
  assert.equal(result.phaseChanged, false);
  assert.equal(result.executionReplayed, false);
  assert.equal(result.signed, false);
});
test('success text without matching terminal identity remains unresolved', () => {
  const { row, log, pod } = fixture();
  for (const invalid of [{ ...pod, podStatus: 'Running' }, { ...pod, resourceId: '/another-cluster' },
    { ...pod, podName: 'another-pod' }, { ...pod, podUid: '' }])
    assert.equal(assessArchivedRollout(row, [log], [invalid]).status, 'UNRESOLVED_ARCHIVE_EVIDENCE');
});
test('contradictory image or failure evidence is not hidden by a success marker', () => {
  const { row, log, pod } = fixture();
  assert.equal(assessArchivedRollout(row, [log, { ...log, verifiedImage: 'another-image' }], [pod]).status, 'CONFLICTING_ARCHIVE_EVIDENCE');
  assert.equal(assessArchivedRollout(row, [log], [pod, { ...pod, podStatus: 'Failed' }]).status, 'CONFLICTING_ARCHIVE_EVIDENCE');
});
test('corrupt original records and wrong runbook/tenant are rejected', () => {
  const { row } = fixture();
  for (const invalid of [{ ...row, result: '{}' }, { ...row, tenant_id: row.correlation_id },
    { ...row, runbook_id: 'financial-runbook' }]) assert.throws(() => assessArchivedRollout(invalid, [], []));
});
test('out-of-window or incomplete archive evidence never implies historical completion', () => {
  const { row, log, pod } = fixture();
  assert.equal(assessArchivedRollout(row, [], [pod]).status, 'UNRESOLVED_ARCHIVE_EVIDENCE');
  assert.equal(assessArchivedRollout(row, [log], [{ ...pod, observedAtUtc: '2026-10-15T07:20:00Z' }]).status, 'UNRESOLVED_ARCHIVE_EVIDENCE');
});
test('failure-only evidence is distinguished from contradictions without asserting Job finality or rollback', () => {
  const { row, pod } = fixture();
  const result = assessArchivedRollout(row, [], [{ ...pod, podStatus: 'Failed', containerStatusReason: 'Error' }]);
  assert.equal(result.status, 'REVIEWABLE_POD_FAILURE_EVIDENCE_NOT_APPLIED');
  assert.equal(result.historicalPhase, 'ACCEPTED');
  assert.equal(result.phaseChanged, false);
  assert.equal(result.executionReplayed, false);
  assert.ok(result.limitations.some(value => value.includes('rollback')));
  assert.equal(result.evidence[0].observedPodStatus, 'Failed');
});
test('a failed pod outside the request window or without a UID does not become reviewable failure evidence', () => {
  const { row, pod } = fixture();
  for (const invalid of [{ ...pod, podStatus: 'Failed', podUid: '' },
    { ...pod, podStatus: 'Failed', observedAtUtc: '2026-10-15T07:20:00Z' }])
    assert.equal(assessArchivedRollout(row, [], [invalid]).status, 'UNRESOLVED_ARCHIVE_EVIDENCE');
});