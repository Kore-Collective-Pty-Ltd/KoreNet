import { GADGET_AUDIT_READ_ID as id, normalizeGadgetGrantDispatch as normalize } from './gadgetAuditReadDispatch';
import { gadgetAuditReadRegistration } from './gadgetAuditReadRegistration';

const correlation = '11111111-1111-4111-8111-111111111111';
const result = (receipt: Record<string, unknown>) => ({
  status: 'COMPLETED', exitCode: 0, stderrTail: '',
  stdoutTail: JSON.stringify({ runbookId: id, correlationId: correlation, ...receipt }),
});

test('source registration remains disabled without exact enablement and retains gates', () => {
  const disabled = gadgetAuditReadRegistration({});
  expect(disabled.disabledForExecution).toBe(true);
  expect(disabled.approvalEnvelopeRequired && disabled.pnrPreflightRequired).toBe(true);
  expect(disabled.movesMoney || disabled.setsCustomerVisible).toBe(false);
  const enabled = gadgetAuditReadRegistration({
    RUNBOOK_ENABLE_GADGET_AUDIT_READ_PREREQUISITES: 'true',
  });
  expect(enabled.disabledForExecution).toBe(false);
});

test('workflow dispatch acceptance is never installation completion', () => {
  expect(normalize(id, correlation, result({ status: 'ACCEPTED', completionVerified: false })).status).toBe('ACCEPTED');
});

test.each([
  { status: 'COMPLETED' },
  { status: 'ACCEPTED', completionVerified: true },
  { status: 'ACCEPTED' },
  { status: 'ACCEPTED', completionVerified: false, correlationId: 'other' },
  { status: 'DRY_RUN_VALIDATED' },
])('rejects unverified receipts %p', receipt => {
  expect(() => normalize(id, correlation, result(receipt))).toThrow();
});

test('dry-run explicitly denies execution and unrelated results are untouched', () => {
  const dry = result({ status: 'DRY_RUN_VALIDATED', executed: false });
  expect(normalize(id, correlation, dry)).toBe(dry);
  const unrelated = { ...dry, stdoutTail: 'not-json' };
  expect(normalize('another-runbook', correlation, unrelated)).toBe(unrelated);
  expect(normalize(id, correlation, { ...unrelated, status: 'FAILED' }).status).toBe('FAILED');
});
