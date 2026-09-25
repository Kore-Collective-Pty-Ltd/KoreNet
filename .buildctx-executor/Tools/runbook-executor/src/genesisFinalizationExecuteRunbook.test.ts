import fs from 'node:fs';
import path from 'node:path';
import {
  GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
  dispatchGenesisFinalizationExecuteRunbook,
} from './genesisFinalizationExecuteRunbook';

const VALID_TENANT_ID = '11111111-2222-4333-8444-555555555555';
const VALID_INTENT = {
  runbookId: GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
  requestedAction: 'EXECUTE_GENESIS_FINALIZATION',
  verificationOnly: false,
  movesMoney: false,
};

describe('Genesis Finalization execute runbook', () => {
  test('rejects a runbookId mismatch', async () => {
    const result = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      'CONFIRM RUNBOOK EXECUTION: RB-SOMETHING-ELSE-001',
      'RB-SOMETHING-ELSE-001',
      { tenantId: VALID_TENANT_ID, executionIntentObject: VALID_INTENT },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('runbookId mismatch');
  });

  test('rejects unexpected caller-controlled parameters', async () => {
    const result = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      {
        tenantId: VALID_TENANT_ID,
        endpoint: 'http://attacker.example/execute',
        executionIntentObject: VALID_INTENT,
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('unexpected parameters');
  });

  test('rejects a missing or malformed tenantId', async () => {
    const missing = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      { executionIntentObject: VALID_INTENT },
    );
    expect(missing.status).toBe('FAILED');
    expect(missing.stderrTail).toContain('tenantId must be an approval-bound UUID');

    const malformed = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      { tenantId: 'not-a-uuid', executionIntentObject: VALID_INTENT },
    );
    expect(malformed.status).toBe('FAILED');
    expect(malformed.stderrTail).toContain('tenantId must be an approval-bound UUID');
  });

  test('rejects an executionIntentObject mismatch', async () => {
    const result = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      {
        tenantId: VALID_TENANT_ID,
        executionIntentObject: { ...VALID_INTENT, verificationOnly: true },
      },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject mismatch');
  });

  test('rejects an out-of-range or empty sections array', async () => {
    const empty = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      { tenantId: VALID_TENANT_ID, sections: [], executionIntentObject: VALID_INTENT },
    );
    expect(empty.status).toBe('FAILED');
    expect(empty.stderrTail).toContain('sections must be a non-empty array of integers 1-18');

    const outOfRange = await dispatchGenesisFinalizationExecuteRunbook(
      'correlation-id',
      `CONFIRM RUNBOOK EXECUTION: ${GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID}`,
      GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID,
      { tenantId: VALID_TENANT_ID, sections: [19], executionIntentObject: VALID_INTENT },
    );
    expect(outOfRange.status).toBe('FAILED');
    expect(outOfRange.stderrTail).toContain('sections must be a non-empty array of integers 1-18');
  });

  test('is dry-run-first, tenant-scoped, exact-endpoint, and registered', () => {
    const source = fs.readFileSync(path.join(__dirname, 'genesisFinalizationExecuteRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    expect(source).toContain(
      "const BASE_URL = 'http://korenet-korenet-api.default.svc.cluster.local:8080/api/genesis/finalization'",
    );
    expect(source).toContain("parameters['execute'] !== true");
    expect(source).toContain("mode: 'DRY_RUN'");
    expect(source).toContain("SUCCESS_STATUS = 'CompletedSuccess'");
    expect(source).not.toContain("parameters['tenantId'] as string");
    expect(index).toContain('GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID');
  });
});
