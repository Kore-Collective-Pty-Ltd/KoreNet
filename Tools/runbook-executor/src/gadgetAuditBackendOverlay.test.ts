import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
const { transform }: {
  transform: (text: string, expectedHash: string, source: string, mode?: string) => {
    edits: number; updated: string; baseSha256: string;
  };
} = require('../runtime/prepareGadgetBackendRepairOverlay.cjs');
const hash = (text: string) => createHash('sha256').update(text).digest('hex');
const base = `const EMERGENCY_PAYROLL_RUNBOOKS = [];
async function execute() {
  if (SCRIPT_RUNBOOK_SCRIPTS[runbookId]) { result = dispatchSimplePythonRunbook(); }
}`;
const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');

test('Prime profile inserts only its diagnostic handler while preserving existing backend path', () => {
  const output = transform(base, hash(base), source, 'prime-sql');
  expect(output.edits).toBe(2);
  expect(output.updated).toContain('dispatchPrimeSqlDiagnostics');
  expect(output.updated).toContain('primeSqlDiagnosticsRegistration');
  expect(output.updated).not.toContain('dispatchGadgetAuditBackendRepair');
  expect(output.updated).toContain('result = dispatchSimplePythonRunbook()');
  expect(() => transform(base, hash(base), source, 'unknown')).toThrow('Unknown overlay');
});

test('two insertions preserve original runtime and compile the actual canonical handler', () => {
  const output = transform(base, hash(base), source);
  expect(output.edits).toBe(2);
  expect(output.updated).toContain('dispatchGadgetAuditBackendRepair');
  expect(output.updated).toContain('parameters, approvalEnvelope, authority.publicKeyPem');
  expect(output.updated).toContain('RUNBOOK_EXECUTION_FAILED');
  expect(output.updated).toContain('result = dispatchSimplePythonRunbook()');
  expect(output.baseSha256).toBe(hash(base));
});

test('refuses changed base, unknown integration points and duplicate handlers', () => {
  expect(() => transform(base, '0'.repeat(64), source)).toThrow('controller hash');
  const changed = base.replace('EMERGENCY_PAYROLL_RUNBOOKS', 'other');
  expect(() => transform(changed, hash(changed), source)).toThrow('integration points');
  expect(() => transform(base, hash(base), source + `
    if (runbookId === GADGET_BACKEND_REPAIR_ID) {}`)).toThrow('missing or ambiguous');
});
