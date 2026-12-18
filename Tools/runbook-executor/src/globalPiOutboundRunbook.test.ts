import * as fs from 'fs';
import * as path from 'path';
import {
  executeGlobalPiOutbound,
  globalPiOutboundSpecFor,
  loadGlobalPiOutboundConfig,
  GLOBALPI_JPM_DEFAULT_ENDPOINT_PATH,
  GLOBALPI_OUTBOUND_RUNBOOK_IDS,
  GLOBALPI_OUTBOUND_SPECS,
  GlobalPiOutboundConfig,
  GlobalPiOutboundSpec,
} from './globalPiOutboundRunbook';

const correlationId = '7c1e4d20-8a3b-4f6c-9d2e-5b0a1f3c8e47';

const config: GlobalPiOutboundConfig = {
  apiBaseUrl: 'http://korenet-api.default.svc.cluster.local:8080',
  endpointPath: GLOBALPI_JPM_DEFAULT_ENDPOINT_PATH,
  reservationPath: 'api/v1/treasury/reservations',
  apiToken: 'test-token',
  allowedHosts: ['korenet-api.default.svc.cluster.local'],
  timeoutMs: 60000,
  jwtSigningKeyFile: '/nonexistent',
  tenantId: 'vector-zulu',
};

const SPEC = GLOBALPI_OUTBOUND_SPECS[1]; // JPM → BofA Fedwire, Delta Energis
const RISKY_SPEC = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BCEY-SWIFT-USD477777777-001');
const EIB_SPEC = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-EIB-SWIFT-USD477777777-001');

function baseParameters(spec: GlobalPiOutboundSpec): Record<string, unknown> {
  return {
    instructionId: spec.instructionId,
    uetr: spec.uetr,
    senderTreasuryId: 'TREASURY-AMERICAS-USD-001',
    senderBic: 'CHASUS33XXX',
    senderAccountSecretRef: 'koreconfigsa/JPM-ACCOUNT-NUMBER',
    beneficiaryId: spec.beneficiaryId,
    beneficiaryName: spec.beneficiaryName,
    beneficiaryBic: spec.beneficiaryBic,
    beneficiaryAccountNumber: `00000000${spec.beneficiaryAccountSuffix}`,
    beneficiaryScreeningStatus: spec.screeningStatus,
    amount: spec.amount,
    currency: spec.currency,
    rail: spec.rail,
    corridor: spec.corridor,
    purpose: spec.purpose,
    sourceVaultId: spec.sourceVaultId,
    riskAttestations: [...spec.requiredRiskAttestations],
    clearedFundsAttested: true,
    complianceCleared: true,
    executionIntentObject: {
      runbookId: spec.runbookId,
      requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
      instructionId: spec.instructionId,
      verificationOnly: false,
    },
  };
}

function bankResponse(overrides: Record<string, unknown> = {}) {
  return JSON.stringify({
    success: true,
    paymentId: 'JPM-PMT-9f21c4a82b6e',
    bankReference: 'IMAD-20261008QMGTNP',
    status: 'ACCEPTED',
    amount: 7777777.77,
    currency: 'USD',
    beneficiaryAccount: '000000009851',
    ...overrides,
  });
}

function okRequest(captured?: { url?: string; init?: RequestInit }) {
  return async (url: URL, init: RequestInit) => {
    if (captured) {
      captured.url = url.toString();
      captured.init = init;
    }
    return { status: 200, body: bankResponse() };
  };
}

const TEST_RESERVATION_ID = '9a3d0d70-6c02-4f84-9c4f-4d20fe30f001';

type MockRequest = (url: URL, init: RequestInit) => Promise<{ status: number; body: string }>;

function reservationPrepareResponse(overrides: Record<string, unknown> = {}) {
  return JSON.stringify({
    reservationId: TEST_RESERVATION_ID,
    vaultId: 'CHASUS33_CORRIDOR',
    currency: 'USD',
    amount: 688000,
    status: 'RESERVED',
    expiresAt: '2026-12-02T00:00:00Z',
    correlationId,
    idempotent: false,
    ...overrides,
  });
}

function reservationCommitResponse(overrides: Record<string, unknown> = {}) {
  return JSON.stringify({
    reservationId: TEST_RESERVATION_ID,
    vaultId: 'CHASUS33_CORRIDOR',
    currency: 'USD',
    amount: 688000,
    status: 'COMMITTED',
    ...overrides,
  });
}

function reservationAware(
  paymentRequest: MockRequest,
  prepareResponse?: { status: number; body: string },
  commitResponse?: { status: number; body: string },
): MockRequest {
  return async (url: URL, init: RequestInit) => {
    if (url.pathname.endsWith('/api/v1/treasury/reservations/prepare')) {
      return prepareResponse ?? { status: 200, body: reservationPrepareResponse() };
    }
    if (url.pathname.endsWith(`/api/v1/treasury/reservations/${TEST_RESERVATION_ID}/commit`)) {
      return commitResponse ?? { status: 200, body: reservationCommitResponse() };
    }
    return paymentRequest(url, init);
  };
}

async function expectRejection(
  spec: GlobalPiOutboundSpec,
  overrides: Record<string, unknown>,
  expected: RegExp,
) {
  await expect(
    executeGlobalPiOutbound({
      runbookId: spec.runbookId,
      parameters: { ...baseParameters(spec), ...overrides },
      correlationId,
      config,
      request: okRequest(),
    }),
  ).rejects.toThrow(expected);
}

describe('GlobalPI outbound specs', () => {
  it('covers all eight ledger-sync instructions exactly once', () => {
    expect(GLOBALPI_OUTBOUND_RUNBOOK_IDS.length).toBe(8);
    const instructionIds = GLOBALPI_OUTBOUND_SPECS.map((s) => s.instructionId);
    expect(new Set(instructionIds).size).toBe(8);
    expect(instructionIds).toEqual([
      'GLOBALPI-OUT-20261007-001',
      'GLOBALPI-OUT-20261007-002',
      'GLOBALPI-OUT-20261007-003',
      'GLOBALPI-OUT-20261007-004',
      'GLOBALPI-OUT-20261007-005',
      'GLOBALPI-OUT-20261007-006',
      'GLOBALPI-OUT-20261007-007',
      'GLOBALPI-OUT-20261201-001',
    ]);
  });

  it('keeps instruction UETRs aligned with the manifest', () => {
    const fs2 = require('fs') as typeof fs;
    const yamlText = fs2.readFileSync(
      path.join(__dirname, '../../..', 'config/treasury/globalpi-ledger-sync-instructions.yaml'),
      'utf8',
    );
    for (const spec of GLOBALPI_OUTBOUND_SPECS) {
      expect(yamlText).toContain(spec.instructionId);
    }
  });

  it('throws on an unregistered runbook id', () => {
    expect(() => globalPiOutboundSpecFor('RB-NOPE-001')).toThrow(/No GlobalPI outbound spec/);
  });
});

describe('executeGlobalPiOutbound', () => {
  it('submits the payment order and returns only bank-issued identifiers', async () => {
    const captured: { url?: string; init?: RequestInit } = {};
    const result = await executeGlobalPiOutbound({
      runbookId: SPEC.runbookId,
      parameters: baseParameters(SPEC),
      correlationId,
      config,
      request: okRequest(captured),
    });

    expect(result.status).toBe('SUBMITTED');
    expect(result.bankInstructionSent).toBe(true);
    expect(result.paymentId).toBe('JPM-PMT-9f21c4a82b6e');
    expect(result.bankReference).toBe('IMAD-20261008QMGTNP');
    expect(result.uetr).toBe(SPEC.uetr);
    expect(captured.url).toContain('api/jpmorgan-treasury/payment-orders');
    const body = JSON.parse(String(captured.init?.body)) as Record<string, unknown>;
    expect(body['instructionId']).toBe(SPEC.instructionId);
    expect(body['uetr']).toBe(SPEC.uetr);
    expect(typeof body['amount']).toBe('string');
    expect(body['amount']).toBe(SPEC.amount);
    expect(body['senderAccountSecretRef']).toBe('koreconfigsa/JPM-ACCOUNT-NUMBER');
    expect(String(captured.init?.headers && (captured.init.headers as Record<string, string>)['x-idempotency-key']))
      .toBe(SPEC.uetr);
    // The sender account never traverses the executor: only a secret ref.
    expect(body['senderAccountNumber']).toBeUndefined();
    expect(Object.keys(body).filter((k) => k.startsWith('sender')))
      .toEqual(['senderTreasuryId', 'senderAccountSecretRef']);
  });

  it('leaves a non-ack bank status at PRE_ACK', async () => {
    // ACCEPTED means the API took the order; the bank has not acknowledged it.
    const result = await executeGlobalPiOutbound({
      runbookId: SPEC.runbookId,
      parameters: baseParameters(SPEC),
      correlationId,
      config,
      request: okRequest(),
    });
    expect(result.ackStage).toBe('PRE_ACK');
    expect(result.bankAcknowledgedAt).toBeNull();
  });

  it('keeps reservation-funded API acceptance at PRE_ACK without final credit', async () => {
    const spec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    const paths: string[] = [];
    const mock = reservationAware(async () => ({
      status: 200,
      body: bankResponse({ status: 'ACCEPTED', amount: 688000.00,
        beneficiaryAccount: '012180001914237546' }),
    }));
    const result = await executeGlobalPiOutbound({
      runbookId: spec.runbookId,
      parameters: { ...baseParameters(spec), beneficiaryAccountNumber: '012180001914237546' },
      correlationId, config,
      request: async (url, init) => { paths.push(url.pathname); return mock(url, init); },
    });
    expect(paths).toHaveLength(3);
    expect(paths[0]).toMatch(/reservations\/prepare$/);
    expect(paths[1]).toMatch(/payment-orders$/);
    expect(paths[2]).toMatch(/reservations\/[^/]+\/commit$/);
    expect(result.treasuryReservationStatus).toBe('COMMITTED');
    expect(result.ackStage).toBe('PRE_ACK');
    expect(result.bankAcknowledgedAt).toBeNull();
    expect(result.creditFinal).toBe(false);
    expect(result.settlementEvidence).toBe('PENDING_BANK_CONFIRMATION');
  });

  it('maps a pain.002 acceptance to ACKNOWLEDGED with the bank timestamp', async () => {
    const result = await executeGlobalPiOutbound({
      runbookId: SPEC.runbookId,
      parameters: baseParameters(SPEC),
      correlationId,
      config,
      request: async () => ({
        status: 200,
        body: bankResponse({ status: 'ACCP', acknowledgedAt: '2026-10-09T11:20:00Z' }),
      }),
    });
    expect(result.ackStage).toBe('ACKNOWLEDGED');
    expect(result.bankAcknowledgedAt).toBe('2026-10-09T11:20:00Z');
  });

  it('acknowledges without a timestamp if the bank supplied none', async () => {
    const result = await executeGlobalPiOutbound({
      runbookId: SPEC.runbookId,
      parameters: baseParameters(SPEC),
      correlationId,
      config,
      request: async () => ({
        status: 200,
        body: bankResponse({ status: 'ACKNOWLEDGED' }),
      }),
    });
    expect(result.ackStage).toBe('ACKNOWLEDGED');
    expect(result.bankAcknowledgedAt).toBeNull();
  });

  it('never reports settlement — creditFinal is always false', async () => {
    const result = await executeGlobalPiOutbound({
      runbookId: SPEC.runbookId,
      parameters: baseParameters(SPEC),
      correlationId,
      config,
      request: okRequest(),
    });
    expect(result.creditFinal).toBe(false);
    expect(result.settlementEvidence).toBe('PENDING_BANK_CONFIRMATION');
  });

  it('refuses drift in any approval-pinned field', async () => {
    await expectRejection(SPEC, { amount: '7777777.78' }, /amount must be/);
    await expectRejection(SPEC, { currency: 'ZAR' }, /currency must be/);
    await expectRejection(SPEC, { rail: 'SWIFT_GPI' }, /rail must be/);
    await expectRejection(SPEC, { corridor: 'JPM-WF-US' }, /corridor must be/);
    await expectRejection(SPEC, { beneficiaryBic: 'WFBIUS6SXXX' }, /beneficiaryBic must be/);
    await expectRejection(SPEC, { instructionId: 'GLOBALPI-OUT-20261007-005' }, /instructionId must be/);
    await expectRejection(SPEC, { uetr: 'a3ceae4c-2523-550f-9324-0047311b4eea' }, /uetr must be/);
  });

  it('refuses a beneficiary account that is not the approved one', async () => {
    await expectRejection(SPEC, { beneficiaryAccountNumber: '000000001234' }, /approved suffix 9851/);
    await expectRejection(SPEC, { beneficiaryAccountNumber: '!!' }, /alphanumeric/);
    await expectRejection(SPEC, { beneficiaryAccountNumber: undefined }, /beneficiaryAccountNumber/);
  });

  it('refuses a placeholder or raw-number sender account reference', async () => {
    await expectRejection(SPEC, { senderAccountSecretRef: 'UNRESOLVED' }, /Key Vault secret reference/);
    await expectRejection(SPEC, { senderAccountSecretRef: 'REQUIRED_BEFORE_EXECUTION' }, /Key Vault/);
    await expectRejection(SPEC, { senderAccountSecretRef: '2919550605' }, /not a placeholder or a raw account number/);
    await expectRejection(SPEC, { senderAccountSecretRef: undefined }, /senderAccountSecretRef/);
  });

  it('refuses an intent bound to another runbook, instruction or verification-only', async () => {
    await expectRejection(
      SPEC,
      {
        executionIntentObject: {
          runbookId: 'RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001',
          requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
          instructionId: SPEC.instructionId,
          verificationOnly: false,
        },
      },
      /runbookId mismatch/,
    );
    await expectRejection(
      SPEC,
      {
        executionIntentObject: {
          runbookId: SPEC.runbookId,
          requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
          instructionId: 'GLOBALPI-OUT-20261007-006',
          verificationOnly: false,
        },
      },
      /instructionId mismatch/,
    );
    await expectRejection(
      SPEC,
      {
        executionIntentObject: {
          runbookId: SPEC.runbookId,
          requestedAction: 'SUBMIT_GLOBALPI_OUTBOUND_PAYMENT',
          instructionId: SPEC.instructionId,
          verificationOnly: true,
        },
      },
      /verificationOnly must be false/,
    );
  });

  it.each([[false], [undefined], ['true']])(
    'refuses when clearedFundsAttested is %p',
    async (value) => {
      await expectRejection(SPEC, { clearedFundsAttested: value }, /clearedFundsAttested/);
    },
  );

  it('refuses when the compliance attestation is missing', async () => {
    await expectRejection(SPEC, { complianceCleared: false }, /complianceCleared/);
  });

  it('enforces open risk flags on flagged beneficiaries', async () => {
    // Bank of Ceylon beneficiary carries five open flags; all must be attested.
    const params = baseParameters(RISKY_SPEC);
    await expect(
      executeGlobalPiOutbound({
        runbookId: RISKY_SPEC.runbookId,
        parameters: { ...params, riskAttestations: ['DR-01', 'DR-02'] },
        correlationId,
        config,
        request: okRequest(),
      }),
    ).rejects.toThrow(/missing required flags: DR-03, DR-04, DR-05/);

    await expect(
      executeGlobalPiOutbound({
        runbookId: RISKY_SPEC.runbookId,
        parameters: { ...params, riskAttestations: undefined },
        correlationId,
        config,
        request: okRequest(),
      }),
    ).rejects.toThrow(/riskAttestations must enumerate/);

    // Fully enumerated: the order submits.
    const result = await executeGlobalPiOutbound({
      runbookId: RISKY_SPEC.runbookId,
      parameters: params,
      correlationId,
      config,
      request: async () => ({
        status: 200,
        body: bankResponse({ amount: 477777777.77, beneficiaryAccount: '000000009633' }),
      }),
    });
    expect(result.status).toBe('SUBMITTED');
    expect(result.amount).toBe('477777777.77');
  });

  it('submits the EIB leg without attestation now the name note is resolved', async () => {
    // The CIS sheet confirmed the registered legal name; the spec carries no
    // required attestations, so an empty riskAttestations submits.
    const result = await executeGlobalPiOutbound({
      runbookId: EIB_SPEC.runbookId,
      parameters: { ...baseParameters(EIB_SPEC), riskAttestations: [] },
      correlationId,
      config,
      request: async () => ({
        status: 200,
        body: bankResponse({ amount: 477777777.77, beneficiaryAccount: 'AE100340003708501517102' }),
      }),
    });
    expect(result.status).toBe('SUBMITTED');
    expect(result.beneficiaryName).toBe('Khadija Islam Perfume Trading L.L.C');
  });

  it('submits the BBVA México leg only with all five risk attestations', async () => {
    const bbvaSpec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    const params = baseParameters(bbvaSpec);
    expect(params['amount']).toBe('688000.00');
    expect(params['beneficiaryScreeningStatus']).toBe('UNSCREENED');

    await expect(
      executeGlobalPiOutbound({
        runbookId: bbvaSpec.runbookId,
        parameters: { ...params, riskAttestations: ['BBVA-MX-01', 'BBVA-MX-02'] },
        correlationId,
        config,
        request: okRequest(),
      }),
    ).rejects.toThrow(/missing required flags: BBVA-MX-03, BBVA-MX-04, BBVA-MX-05/);

    const captured: { url?: string; init?: RequestInit } = {};
    const result = await executeGlobalPiOutbound({
      runbookId: bbvaSpec.runbookId,
      parameters: {
        ...params,
        beneficiaryAccountNumber: '012180001914237546',
      },
      correlationId,
      config,
      request: reservationAware(async (url, init) => {
        captured.url = url.toString();
        captured.init = init;
        return {
          status: 200,
          body: bankResponse({
            amount: 688000.00,
            beneficiaryAccount: '012180001914237546',
          }),
        };
      }),
    });

    expect(result.status).toBe('SUBMITTED');
    expect(result.amount).toBe('688000.00');
    expect(result.beneficiaryBic).toBe('BCMRMXMMXXX');
    expect(result.creditFinal).toBe(false);
    expect(result.sourceVaultId).toBe('CHASUS33_CORRIDOR');
    expect(result.treasuryReservationId).toBe(TEST_RESERVATION_ID);
    expect(result.treasuryReservationStatus).toBe('COMMITTED');
    const body = JSON.parse(String(captured.init?.body)) as Record<string, unknown>;
    expect(body['beneficiaryAccountNumber']).toBe('012180001914237546');
    expect(body['beneficiaryBic']).toBe('BCMRMXMMXXX');
    expect(body['corridor']).toBe('JPM-BBVA-MX');
    expect(body['senderAccountSecretRef']).toBe('koreconfigsa/JPM-ACCOUNT-NUMBER');
  });

  it('refuses the BBVA leg when the signed source vault differs from the pinned vault', async () => {
    const bbvaSpec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    let httpCalls = 0;
    await expect(
      executeGlobalPiOutbound({
        runbookId: bbvaSpec.runbookId,
        parameters: {
          ...baseParameters(bbvaSpec),
          beneficiaryAccountNumber: '012180001914237546',
          sourceVaultId: 'UNPINNED-VAULT',
        },
        correlationId,
        config,
        request: reservationAware(async () => {
          httpCalls += 1;
          return { status: 200, body: bankResponse() };
        }),
      }),
    ).rejects.toThrow(/sourceVaultId must be CHASUS33_CORRIDOR/);
    expect(httpCalls).toBe(0);
  });

  it('does not dispatch BBVA when treasury reservation preparation is refused', async () => {
    const bbvaSpec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    let paymentCalls = 0;
    await expect(
      executeGlobalPiOutbound({
        runbookId: bbvaSpec.runbookId,
        parameters: {
          ...baseParameters(bbvaSpec),
          beneficiaryAccountNumber: '012180001914237546',
        },
        correlationId,
        config,
        request: reservationAware(
          async () => {
            paymentCalls += 1;
            return {
              status: 200,
              body: bankResponse({ amount: 688000.00, beneficiaryAccount: '012180001914237546' }),
            };
          },
          { status: 409, body: 'insufficient cleared funds' },
        ),
      }),
    ).rejects.toThrow(/source treasury reservation was not prepared; payment instruction not sent/);
    expect(paymentCalls).toBe(0);
  });

  it('keeps the BBVA reservation open when payment submission outcome is unknown', async () => {
    const bbvaSpec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    const paths: string[] = [];
    await expect(
      executeGlobalPiOutbound({
        runbookId: bbvaSpec.runbookId,
        parameters: {
          ...baseParameters(bbvaSpec),
          beneficiaryAccountNumber: '012180001914237546',
        },
        correlationId,
        config,
        request: reservationAware(async (url) => {
          paths.push(url.pathname);
          return { status: 500, body: 'bank connector timeout' };
        }),
      }),
    ).rejects.toThrow(/outcome is UNKNOWN and requires bank inquiry/);
    expect(paths.some((p) => p.includes('/release'))).toBe(false);
    expect(paths.some((p) => p.includes('/commit'))).toBe(false);
    expect(paths.filter((p) => p.includes('/payment-orders')).length).toBe(1);
  });

  it('requires treasury reconciliation if BBVA is bank-accepted but reservation commit fails', async () => {
    const bbvaSpec = globalPiOutboundSpecFor('RB-GLOBALPI-JPM-BBVA-MX-SWIFT-USD688000-001');
    await expect(
      executeGlobalPiOutbound({
        runbookId: bbvaSpec.runbookId,
        parameters: {
          ...baseParameters(bbvaSpec),
          beneficiaryAccountNumber: '012180001914237546',
        },
        correlationId,
        config,
        request: reservationAware(
          async () => ({
            status: 200,
            body: bankResponse({ amount: 688000.00, beneficiaryAccount: '012180001914237546' }),
          }),
          undefined,
          { status: 500, body: 'database unavailable' },
        ),
      }),
    ).rejects.toThrow(/bank instruction was accepted.*treasury reconciliation required/);
  });

  it('keeps the BBVA sender account resolved to the verified Key Vault secret', () => {
    const specPath = path.join(
      __dirname,
      '../../..',
      'config/runbooks/rb-globalpi-jpm-bbva-mx-swift-usd688000-001.yaml',
    );
    const text = fs.readFileSync(specPath, 'utf8');
    expect(text).toContain('accountRef: "KV:koreconfigsa/JPM-ACCOUNT-NUMBER"');
    expect(text).toContain('accountResolution: RESOLVED_VIA_KEYVAULT');
    expect(text).toContain('accountSecretName: JPM-ACCOUNT-NUMBER');
    expect(text).not.toContain('accountRef: UNRESOLVED');
  });

  it('treats a non-2xx as UNKNOWN rather than a failed payment', async () => {
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config,
        request: async () => ({ status: 504, body: 'gateway timeout' }),
      }),
    ).rejects.toThrow(/UNKNOWN and requires bank inquiry/);
  });

  it('rejects a synthetic response — the connector fallback is not bank evidence', async () => {
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config,
        request: async () => ({
          status: 200,
          body: JSON.stringify({
            success: true,
            synthetic: true,
            paymentId: 'INTL-PAY-4F2A91',
            bankReference: 'INTL-CNF-76570850FD',
            status: 'DISPATCHED',
          }),
        }),
      }),
    ).rejects.toThrow(/synthetic/);
  });

  it.each([['paymentId'], ['bankReference'], ['status']])(
    'refuses a success response missing %s',
    async (field) => {
      await expect(
        executeGlobalPiOutbound({
          runbookId: SPEC.runbookId,
          parameters: baseParameters(SPEC),
          correlationId,
          config,
          request: async () => ({ status: 200, body: bankResponse({ [field]: undefined }) }),
        }),
      ).rejects.toThrow(new RegExp(field));
    },
  );

  it.each([['INTL-CNF-76570850FD'], ['INTL-PAY-0000001'], ['SYNTH-12345']])(
    'refuses %s, a locally-generated reference pattern',
    async (fake) => {
      await expect(
        executeGlobalPiOutbound({
          runbookId: SPEC.runbookId,
          parameters: baseParameters(SPEC),
          correlationId,
          config,
          request: async () => ({ status: 200, body: bankResponse({ bankReference: fake }) }),
        }),
      ).rejects.toThrow(/not bank-issued/);
    },
  );

  it('refuses a response that claims SETTLED from a submission endpoint', async () => {
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config,
        request: async () => ({ status: 200, body: bankResponse({ status: 'SETTLED' }) }),
      }),
    ).rejects.toThrow(/not a valid submission status/);
  });

  it('refuses a bank echo that does not match what was sent', async () => {
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config,
        request: async () => ({ status: 200, body: bankResponse({ amount: 1555555.54 }) }),
      }),
    ).rejects.toThrow(/different amount/);
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config,
        request: async () => ({
          status: 200,
          body: bankResponse({ uetr: 'a3ceae4c-2523-550f-9324-0047311b4eea' }),
        }),
      }),
    ).rejects.toThrow(/different UETR/);
  });

  it('refuses a host that is not allowlisted', async () => {
    await expect(
      executeGlobalPiOutbound({
        runbookId: SPEC.runbookId,
        parameters: baseParameters(SPEC),
        correlationId,
        config: { ...config, apiBaseUrl: 'https://attacker.example.com' },
        request: okRequest(),
      }),
    ).rejects.toThrow(/not allowlisted/);
  });

  it('defaults to the treasury payment-orders path', () => {
    const previous = process.env['GLOBALPI_JPM_ENDPOINT_PATH'];
    delete process.env['GLOBALPI_JPM_ENDPOINT_PATH'];
    try {
      const loaded = loadGlobalPiOutboundConfig();
      expect(loaded.endpointPath).toBe('api/jpmorgan-treasury/payment-orders');
    } finally {
      if (previous !== undefined) process.env['GLOBALPI_JPM_ENDPOINT_PATH'] = previous;
    }
  });
});

describe('runbooks_execute wiring', () => {
  const index = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

  it('registers all eight specs via the shared spec table', () => {
    // Registry entries are generated from GLOBALPI_OUTBOUND_SPECS, so the ids
    // live in the spec file rather than inline in index.ts.
    expect(index).toContain("from './globalPiOutboundRunbook'");
    expect(index).toContain('GLOBALPI_OUTBOUND_SPECS.map');
    expect(index).toContain("executionPath: 'globalpi-outbound-payment-order'");
  });

  it('binds a dispatch branch to the shared handler', () => {
    expect(index).toContain('await executeGlobalPiOutbound({');
    expect(index).toContain('isGlobalPiOutboundResult');
  });

  it('keeps each spec file aligned with the registered spec', () => {
    for (const spec of GLOBALPI_OUTBOUND_SPECS) {
      const filename = `rb-${spec.runbookId.replace(/^RB-/, '').toLowerCase()}.yaml`;
      const specPath = path.join(__dirname, '../../..', 'config/runbooks', filename);
      const text = fs.readFileSync(specPath, 'utf8');
      expect(text).toContain(`runbookId: ${spec.runbookId}`);
      expect(text).toContain(`confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: ${spec.runbookId}"`);
      expect(text).toContain(`instructionId: ${spec.instructionId}`);
      expect(text).toContain(`uetr: ${spec.uetr}`);
      expect(text).toContain(`amount: "${spec.amount}"`);
      expect(text).toContain(`accountSuffix: "${spec.beneficiaryAccountSuffix}"`);
      expect(text).toContain(`bic: ${spec.beneficiaryBic}`);
    }
  });
});
