import * as fs from 'fs';
import * as path from 'path';
import {
  executeMlgIoltaWfAch,
  loadMlgIoltaWfAchConfig,
  MLG_IOLTA_WF_ACH_ROUTING,
  MLG_IOLTA_WF_ACH_RUNBOOK_ID,
  MLG_IOLTA_WF_AMOUNT,
  MLG_IOLTA_WF_BENEFICIARY_NAME,
  MLG_IOLTA_WF_BENEFICIARY_VAULT_ID,
  MLG_IOLTA_WF_CURRENCY,
  MLG_IOLTA_WF_DEFAULT_ENDPOINT_PATH,
  MLG_IOLTA_WF_ORDERING_CUSTOMER,
  MLG_IOLTA_WF_REFERENCE,
  MLG_IOLTA_WF_SETTLEMENT_SPEED,
  MLG_IOLTA_WF_SOURCE_ACCOUNT_ID,
  MLG_IOLTA_WF_SOURCE_VAULT_ID,
  MlgIoltaWfAchConfig,
} from './mlgIoltaWfAchRunbook';

const correlationId = '7c1e4d20-8a3b-4f6c-9d2e-5b0a1f3c8e47';

const config: MlgIoltaWfAchConfig = {
  apiBaseUrl: 'http://korenet-api.default.svc.cluster.local:8080',
  endpointPath: MLG_IOLTA_WF_DEFAULT_ENDPOINT_PATH,
  apiToken: 'test-token',
  allowedHosts: ['korenet-api.default.svc.cluster.local'],
  timeoutMs: 60000,
  jwtSigningKeyFile: '/nonexistent',
};

function baseParameters(): Record<string, unknown> {
  return {
    sourceVaultId: MLG_IOLTA_WF_SOURCE_VAULT_ID,
    sourceAccountId: MLG_IOLTA_WF_SOURCE_ACCOUNT_ID,
    orderingCustomer: MLG_IOLTA_WF_ORDERING_CUSTOMER,
    beneficiaryVaultId: MLG_IOLTA_WF_BENEFICIARY_VAULT_ID,
    beneficiaryName: MLG_IOLTA_WF_BENEFICIARY_NAME,
    beneficiaryAccountNumber: '4718820098850',
    beneficiaryRoutingNumber: MLG_IOLTA_WF_ACH_ROUTING,
    amount: MLG_IOLTA_WF_AMOUNT,
    currency: MLG_IOLTA_WF_CURRENCY,
    reference: MLG_IOLTA_WF_REFERENCE,
    settlementSpeed: MLG_IOLTA_WF_SETTLEMENT_SPEED,
    clearedFundsAttested: true,
    complianceCleared: true,
    executionIntentObject: {
      runbookId: MLG_IOLTA_WF_ACH_RUNBOOK_ID,
      requestedAction: 'SUBMIT_MLG_IOLTA_WF_ACH',
      verificationOnly: false,
    },
  };
}

function bankResponse(overrides: Record<string, unknown> = {}) {
  return JSON.stringify({
    success: true,
    operationKoreId: 'KORE-OP-20260906-4417',
    paymentId: 'PMT-9f21c4a8-2b6e',
    traceNumber: '121000248990117',
    escrowId: 'ESC-77213',
    status: 'ACCEPTED',
    amount: 777777.77,
    currency: 'USD',
    beneficiaryAccount: '4718820098850',
    ...overrides,
  });
}

function okRequest(captured?: { url?: string; body?: Record<string, unknown> }) {
  return async (url: URL, init: RequestInit) => {
    if (captured) {
      captured.url = url.toString();
      captured.body = JSON.parse(String(init.body)) as Record<string, unknown>;
    }
    return { status: 200, body: bankResponse() };
  };
}

async function expectRejection(overrides: Record<string, unknown>, expected: RegExp) {
  await expect(
    executeMlgIoltaWfAch({
      parameters: { ...baseParameters(), ...overrides },
      correlationId,
      config,
      request: okRequest(),
    }),
  ).rejects.toThrow(expected);
}

describe('RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001', () => {
  it('submits the ACH entry and returns only bank-issued identifiers', async () => {
    const captured: { url?: string; body?: Record<string, unknown> } = {};
    const result = await executeMlgIoltaWfAch({
      parameters: baseParameters(),
      correlationId,
      config,
      request: okRequest(captured),
    });

    expect(result.status).toBe('SUBMITTED');
    expect(result.bankInstructionSent).toBe(true);
    expect(result.movementExecuted).toBe(true);
    expect(result.paymentId).toBe('PMT-9f21c4a8-2b6e');
    expect(result.traceNumber).toBe('121000248990117');
    expect(result.escrowId).toBe('ESC-77213');
    expect(result.amount).toBe('777777.77');
    expect(captured.url).toContain('api/wells-fargo-ach/vault-to-account');
    expect(captured.body?.['settlementSpeed']).toBe('STANDARD');
    expect(captured.body?.['amount']).toBe(777777.77);
  });

  it('reports submission as non-final because ACH returns can still arrive', async () => {
    const result = await executeMlgIoltaWfAch({
      parameters: baseParameters(),
      correlationId,
      config,
      request: okRequest(),
    });

    expect(result.creditFinal).toBe(false);
    expect(result.returnWindowDays).toBe(5);
  });

  it('refuses SAME_DAY because STANDARD is what the runbook approved', async () => {
    await expectRejection({ settlementSpeed: 'SAME_DAY' }, /settlementSpeed must be STANDARD/);
  });

  it('refuses a beneficiary account that is not the approved one', async () => {
    await expectRejection({ beneficiaryAccountNumber: '4718820091234' }, /approved suffix 8850/);
    await expectRejection({ beneficiaryAccountNumber: 'not-a-number' }, /4 to 17 digits/);
    await expectRejection({ beneficiaryAccountNumber: undefined }, /beneficiaryAccountNumber/);
  });

  it('refuses drift in the pinned source, beneficiary or amount', async () => {
    await expectRejection({ sourceVaultId: 'MSNYUS33_CORRIDOR' }, /sourceVaultId must be/);
    await expectRejection({ orderingCustomer: 'Triple Seven Capital LLC' }, /orderingCustomer must be/);
    // 121000248 is Wells Fargo's wire routing; putting it on an ACH entry is the
    // error an earlier draft of this runbook actually contained.
    await expectRejection({ beneficiaryRoutingNumber: '121000248' }, /beneficiaryRoutingNumber must be/);
    await expectRejection({ amount: '1555555.54' }, /amount must be/);
  });

  it.each([[false], [undefined], ['true']])(
    'refuses when clearedFundsAttested is %p',
    async (value) => {
      await expectRejection({ clearedFundsAttested: value }, /clearedFundsAttested/);
    },
  );

  it('refuses when the compliance attestation is missing', async () => {
    await expectRejection({ complianceCleared: false }, /complianceCleared/);
    await expectRejection({ complianceCleared: undefined }, /complianceCleared/);
  });

  it('refuses an execution intent bound to another runbook or verification-only', async () => {
    await expectRejection(
      {
        executionIntentObject: {
          runbookId: 'RB-WF-MLG-IOLTA-ACH-USD7777777-001',
          requestedAction: 'SUBMIT_MLG_IOLTA_WF_ACH',
          verificationOnly: false,
        },
      },
      /runbookId mismatch/,
    );
    await expectRejection(
      {
        executionIntentObject: {
          runbookId: MLG_IOLTA_WF_ACH_RUNBOOK_ID,
          requestedAction: 'SUBMIT_MLG_IOLTA_WF_ACH',
          verificationOnly: true,
        },
      },
      /verificationOnly must be false/,
    );
  });

  it('treats a non-2xx as UNKNOWN rather than a failed payment', async () => {
    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config,
        request: async () => ({ status: 504, body: 'gateway timeout' }),
      }),
    ).rejects.toThrow(/UNKNOWN and requires bank inquiry/);
  });

  it('refuses a response that reports failure', async () => {
    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config,
        request: async () => ({
          status: 200,
          body: JSON.stringify({ success: false, error: 'insufficient cleared funds' }),
        }),
      }),
    ).rejects.toThrow(/not accepted: insufficient cleared funds/);
  });

  it.each([
    ['paymentId'],
    ['traceNumber'],
    ['escrowId'],
    ['status'],
    ['operationKoreId'],
  ])('refuses a success response missing %s', async (field) => {
    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config,
        request: async () => ({ status: 200, body: bankResponse({ [field]: undefined }) }),
      }),
    ).rejects.toThrow(new RegExp(field));
  });

  it.each([['WF-PAY-20260906120000'], ['WF-TRC-20260906120000'], ['ACH-20260906120000']])(
    'refuses %s, which is a locally-generated reference not a bank one',
    async (fake) => {
      await expect(
        executeMlgIoltaWfAch({
          parameters: baseParameters(),
          correlationId,
          config,
          request: async () => ({ status: 200, body: bankResponse({ traceNumber: fake }) }),
        }),
      ).rejects.toThrow(/not bank-issued/);
    },
  );

  it('refuses a bank echo that does not match what was sent', async () => {
    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config,
        request: async () => ({ status: 200, body: bankResponse({ amount: 1555555.54 }) }),
      }),
    ).rejects.toThrow(/different amount/);

    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config,
        request: async () => ({ status: 200, body: bankResponse({ beneficiaryAccount: '4718820091111' }) }),
      }),
    ).rejects.toThrow(/different beneficiary account/);
  });

  it('refuses a host that is not allowlisted', async () => {
    await expect(
      executeMlgIoltaWfAch({
        parameters: baseParameters(),
        correlationId,
        config: { ...config, apiBaseUrl: 'https://attacker.example.com' },
        request: okRequest(),
      }),
    ).rejects.toThrow(/not allowlisted/);
  });

  it('defaults to the vault-to-account path, never a fabricating submit endpoint', () => {
    const previous = process.env['MLG_IOLTA_WF_ACH_ENDPOINT_PATH'];
    delete process.env['MLG_IOLTA_WF_ACH_ENDPOINT_PATH'];
    try {
      const loaded = loadMlgIoltaWfAchConfig();
      expect(loaded.endpointPath).toBe('api/wells-fargo-ach/vault-to-account');
      expect(loaded.endpointPath).not.toContain('api/v1/ach/');
    } finally {
      if (previous !== undefined) process.env['MLG_IOLTA_WF_ACH_ENDPOINT_PATH'] = previous;
    }
  });
});

describe('runbooks_execute wiring', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

  // The SDK takes the argument before the callback AS the callback. A registration
  // object parked in that position silently replaces the handler for every runbook,
  // which is how this shipped broken once already.
  it('parks nothing between the tool annotations and the execute handler', () => {
    const start = index.indexOf("'runbooks_execute',");
    expect(start).toBeGreaterThan(-1);
    const callbackAt = index.indexOf('async ({ runbookId,', start);
    expect(callbackAt).toBeGreaterThan(start);

    const argumentList = index.slice(start, callbackAt);
    expect(argumentList).not.toMatch(/\bspecPath:/);
    expect(argumentList).not.toMatch(/\bregistered:\s*true/);
    expect(argumentList).not.toMatch(/\brequiredParams:/);
  });

  it('registers the runbook where registeredRunbook() and listRegistered look', () => {
    const registryStart = index.indexOf('const EMERGENCY_PAYROLL_RUNBOOKS');
    const registryEnd = index.indexOf('const PENDING_SPEC_RUNBOOKS');
    expect(registryStart).toBeGreaterThan(-1);
    expect(registryEnd).toBeGreaterThan(registryStart);

    const registry = index.slice(registryStart, registryEnd);
    expect(registry).toContain('runbookId: MLG_IOLTA_WF_ACH_RUNBOOK_ID');
    expect(registry).toContain(
      "specPath: 'config/runbooks/rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml'",
    );
  });

  it('binds a dispatch branch to the handler', () => {
    expect(index).toContain('runbookId === MLG_IOLTA_WF_ACH_RUNBOOK_ID');
    expect(index).toContain('await executeMlgIoltaWfAch({');
  });

  it('keeps the runbook id the executor dispatches on equal to the spec id', () => {
    const spec = fs.readFileSync(
      path.join(__dirname, '../../..', 'config/runbooks/rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml'),
      'utf8',
    );
    expect(spec).toContain(`runbookId: ${MLG_IOLTA_WF_ACH_RUNBOOK_ID}`);
    expect(spec).toContain(
      `confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${MLG_IOLTA_WF_ACH_RUNBOOK_ID}"`,
    );
  });
});
