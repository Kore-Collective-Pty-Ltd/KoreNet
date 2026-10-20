import fs from 'node:fs';
import path from 'node:path';
import {
  GENESIS_RECONCILE_BANK_RUNBOOK_ID,
  dispatchGenesisReconcileBankRunbook,
} from './genesisReconcileBankRunbook';

const REPO_ROOT = path.join(__dirname, '..', '..', '..');
const VALID_INTENT = {
  runbookId: GENESIS_RECONCILE_BANK_RUNBOOK_ID,
  requestedAction: 'PLAN_GENESIS_RECONCILE_FOR_BANK',
  verificationOnly: true,
  movesMoney: false,
};
const PHRASE = `CONFIRM RUNBOOK EXECUTION: ${GENESIS_RECONCILE_BANK_RUNBOOK_ID}`;

function dispatch(parameters: Record<string, unknown>) {
  return dispatchGenesisReconcileBankRunbook(
    'correlation-id',
    PHRASE,
    GENESIS_RECONCILE_BANK_RUNBOOK_ID,
    parameters,
  );
}

describe('Genesis Reconcile bank-scoped runbook', () => {
  afterEach(() => jest.restoreAllMocks());

  test('rejects invalid confirmation and execute types before network access', async () => {
    const network = jest.spyOn(globalThis, 'fetch');
    const parameters = { bankCode: 'STANDARD_BANK', executionIntentObject: VALID_INTENT };
    const invalidPhrase = await dispatchGenesisReconcileBankRunbook(
      'correlation-id', 'wrong', GENESIS_RECONCILE_BANK_RUNBOOK_ID, parameters,
    );
    expect(invalidPhrase.stderrTail).toContain('confirmation phrase mismatch');
    for (const execute of ['true', 1, null, {}]) {
      expect((await dispatch({ ...parameters, execute })).stderrTail).toContain('execute must be a boolean');
    }
    expect(network).not.toHaveBeenCalled();
  });

  test('default planning probes health but never posts', async () => {
    const network = jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 200 }));
    const result = await dispatch({ bankCode: 'STANDARD_BANK', executionIntentObject: VALID_INTENT });
    expect(result.status).toBe('COMPLETED');
    expect(network).toHaveBeenCalledTimes(1);
    expect(network.mock.calls[0][1]?.method).toBe('GET');
    expect(JSON.parse(result.stdoutTail).planOnly).toBe(true);
  });

  test.each(['null', '[]', '"ok"', '{', '{"success":true,"phase":"APPLIED"}'])(
    'refuses malformed or non-dry-run response %s', async body => {
      const network = jest.spyOn(globalThis, 'fetch')
        .mockResolvedValueOnce(new Response('{}', { status: 200 }))
        .mockResolvedValueOnce(new Response(body, { status: 200 }));
      const result = await dispatch({ bankCode: 'STANDARD_BANK', execute: true, executionIntentObject: VALID_INTENT });
      expect(result.status).toBe('FAILED');
      const request = JSON.parse(String(network.mock.calls[1][1]?.body)).request;
      expect(request.mode).toBe(0);
      expect(request.targetScope).toEqual({ type: 1, bankCode: 'STANDARD_BANK' });
      expect(request.requireHumanAck).toBe(true);
    },
  );

  test('returns only the verified dry-run phase', async () => {
    jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('{"success":true,"phase":"DRY_RUN_REPORT"}', { status: 200 }));
    expect((await dispatch({ bankCode: 'STANDARD_BANK', execute: true, executionIntentObject: VALID_INTENT })).status)
      .toBe('COMPLETED');
  });

  test('signs the webhook body when GENESIS_WEBHOOK_SECRET is set', async () => {
    process.env.GENESIS_WEBHOOK_SECRET = 'test-webhook-secret';
    try {
      const network = jest.spyOn(globalThis, 'fetch')
        .mockResolvedValueOnce(new Response('{}', { status: 200 }))
        .mockResolvedValueOnce(new Response('{"success":true,"phase":"DRY_RUN_REPORT"}', { status: 200 }));
      const result = await dispatch({ bankCode: 'STANDARD_BANK', execute: true, executionIntentObject: VALID_INTENT });
      expect(result.status).toBe('COMPLETED');
      const headers = network.mock.calls[1][1]?.headers as Record<string, string>;
      const body = String(network.mock.calls[1][1]?.body);
      const { createHmac } = await import('node:crypto');
      const expected = `sha256=${createHmac('sha256', 'test-webhook-secret').update(body, 'utf8').digest('hex')}`;
      expect(headers['X-Webhook-Signature']).toBe(expected);
    } finally {
      delete process.env.GENESIS_WEBHOOK_SECRET;
    }
  });

  test('omits the signature header when GENESIS_WEBHOOK_SECRET is unset', async () => {
    delete process.env.GENESIS_WEBHOOK_SECRET;
    const network = jest.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response('{}', { status: 200 }))
      .mockResolvedValueOnce(new Response('{"success":true,"phase":"DRY_RUN_REPORT"}', { status: 200 }));
    await dispatch({ bankCode: 'STANDARD_BANK', execute: true, executionIntentObject: VALID_INTENT });
    const headers = network.mock.calls[1][1]?.headers as Record<string, string>;
    expect(headers['X-Webhook-Signature']).toBeUndefined();
  });

  test('rejects a runbookId mismatch', async () => {
    const result = await dispatchGenesisReconcileBankRunbook(
      'correlation-id',
      'CONFIRM RUNBOOK EXECUTION: RB-SOMETHING-ELSE-001',
      'RB-SOMETHING-ELSE-001',
      { bankCode: 'STANDARD_BANK', executionIntentObject: VALID_INTENT },
    );
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('runbookId mismatch');
  });

  test('rejects unexpected caller-controlled parameters', async () => {
    const result = await dispatch({
      bankCode: 'STANDARD_BANK',
      endpoint: 'http://attacker.example/webhook',
      executionIntentObject: VALID_INTENT,
    });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('unexpected parameters');
  });

  test('refuses a caller-supplied mode so the scope cannot be escalated to EXECUTE', async () => {
    const result = await dispatch({
      bankCode: 'STANDARD_BANK',
      mode: 'EXECUTE',
      executionIntentObject: VALID_INTENT,
    });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('unexpected parameters');
  });

  test('rejects a missing or malformed bankCode', async () => {
    const missing = await dispatch({ executionIntentObject: VALID_INTENT });
    expect(missing.status).toBe('FAILED');
    expect(missing.stderrTail).toContain('bankCode must be an approval-bound uppercase bank identifier');

    for (const bankCode of ['', 'standard_bank', 'ALL', '*', 'STANDARD BANK']) {
      const result = await dispatch({ bankCode, executionIntentObject: VALID_INTENT });
      expect(result.status).toBe('FAILED');
      expect(result.stderrTail).toContain('bankCode must be an approval-bound uppercase bank identifier');
    }
  });

  test('rejects an executionIntentObject mismatch', async () => {
    const result = await dispatch({
      bankCode: 'STANDARD_BANK',
      executionIntentObject: { ...VALID_INTENT, verificationOnly: false },
    });
    expect(result.status).toBe('FAILED');
    expect(result.stderrTail).toContain('executionIntentObject mismatch');
  });

  test('rejects out-of-contract environment, minAmount, currencyFilter and maxBatchSize', async () => {
    const environment = await dispatch({
      bankCode: 'STANDARD_BANK',
      environment: 'production',
      executionIntentObject: VALID_INTENT,
    });
    expect(environment.stderrTail).toContain('environment must be one of');

    const minAmount = await dispatch({
      bankCode: 'STANDARD_BANK',
      minAmount: -1,
      executionIntentObject: VALID_INTENT,
    });
    expect(minAmount.stderrTail).toContain('minAmount must be a non-negative number');

    const currency = await dispatch({
      bankCode: 'STANDARD_BANK',
      currencyFilter: ['zar'],
      executionIntentObject: VALID_INTENT,
    });
    expect(currency.stderrTail).toContain('currencyFilter must be a non-empty array');

    const batch = await dispatch({
      bankCode: 'STANDARD_BANK',
      maxBatchSize: 251,
      executionIntentObject: VALID_INTENT,
    });
    expect(batch.stderrTail).toContain('maxBatchSize must be an integer 1-250');
  });

  test('pins the wire ordinals against the C# enum declarations', () => {
    const models = fs.readFileSync(
      path.join(REPO_ROOT, 'Common.Fabric', 'Genesis', 'Reconcile', 'GenesisReconcileModels.cs'),
      'utf8',
    );

    const mode = /public enum GenesisReconcileMode\s*\{([^}]*)\}/.exec(models);
    expect(mode).not.toBeNull();
    const modeMembers = (mode as RegExpExecArray)[1]
      .split(',')
      .map((entry) => entry.trim())
      .filter(Boolean);
    expect(modeMembers.indexOf('DRY_RUN')).toBe(0);

    const scope = /public enum TargetScopeType\s*\{([^}]*)\}/.exec(models);
    expect(scope).not.toBeNull();
    const scopeMembers = (scope as RegExpExecArray)[1]
      .split(',')
      .map((entry) => entry.trim())
      .filter(Boolean);
    expect(scopeMembers.indexOf('BANK')).toBe(1);
  });

  test('is dry-run-first, bank-scoped, exact-endpoint, and registered', () => {
    const source = fs.readFileSync(path.join(__dirname, 'genesisReconcileBankRunbook.ts'), 'utf8');
    const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

    expect(source).toContain('http://genesis-reconcile.korenet.svc.cluster.local:80/api/genesis/reconcile');
    expect(source).toContain("if (parameters['execute'] !== true)");
    expect(source).toContain('const MODE_DRY_RUN = 0;');
    expect(source).toContain('requireHumanAck: true');
    // The dispatcher must never be able to emit an EXECUTE-mode reconcile request.
    expect(source).not.toContain('EXECUTE');

    expect(index).toContain('GENESIS_RECONCILE_BANK_RUNBOOK_ID');
    expect(index).toContain('dispatchGenesisReconcileBankRunbook');
  });

  test('registers a bank-scoped spec that cannot widen to ALL', () => {
    const spec = fs.readFileSync(
      path.join(REPO_ROOT, 'config', 'runbooks', 'RB-GENESIS-RECONCILE-BANK-001.yaml'),
      'utf8',
    );
    expect(spec).toContain('runbookId: RB-GENESIS-RECONCILE-BANK-001');
    expect(spec).toContain('movementExecuted: false');
    expect(spec).toContain('targetScopeType: BANK');
  });
});
