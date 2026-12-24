import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const registry = readFileSync(resolve(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');

const RUNBOOK_ID = 'RB-TRUELAYER-PAYMENT-INITIATE-001';
const SPEC_PATH = 'config/runbooks/rb-truelayer-payment-initiate-001.yaml';
const SCRIPT = 'Scripts/rb_truelayer_payment_initiate_001.py';

describe('TrueLayer payment initiation runbook binding', () => {
  test('is fully registered (not registration-only pending)', () => {
    const registration = index.slice(index.indexOf(`runbookId: '${RUNBOOK_ID}'`));
    expect(registration).not.toBe(index);
    const block = registration.slice(0, 2_800);
    expect(block).toContain(`specPath: '${SPEC_PATH}'`);
    expect(block).toContain(`scriptPath: '${SCRIPT}'`);
    expect(block).toContain("executionPath: 'python-script'");
    expect(block).toContain('executable: true');
    expect(block).toContain('movesMoney: true');
    expect(block).toContain('idempotent: true');
    expect(block).toContain('pnrPreflightRequired: true');
    expect(block).toContain('approvalEnvelopeRequired: true');
    expect(block).toContain('eligibleOnlyAfterArming: true');
    expect(block).toContain('executionIntentRequired: true');
    expect(block).toContain("risk: 'CRITICAL'");
    expect(block).toContain("registrationStatus: 'ACTIVE'");
    expect(block).toContain("implementationStatus: 'READY'");
    expect(block).toContain('RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE');
    expect(registry).toContain(`'${RUNBOOK_ID}': '${SCRIPT}'`);
    // no longer a PENDING_SPEC shadow
    const pending = index.slice(index.indexOf('const PENDING_SPEC_RUNBOOKS'));
    const pendingBlock = pending.slice(0, pending.indexOf(']).map('));
    expect(pendingBlock).not.toContain(RUNBOOK_ID);
    expect(existsSync(resolve(ROOT, SPEC_PATH))).toBe(true);
    expect(existsSync(resolve(ROOT, SCRIPT))).toBe(true);
  });

  test('spec binds the gated initiation contract', () => {
    const spec = parse(readFileSync(resolve(ROOT, SPEC_PATH), 'utf8')) as Record<string, any>;
    expect(spec.runbookId).toBe(RUNBOOK_ID);
    expect(spec.registration.registered).toBe(true);
    expect(spec.registration.executable).toBe(true);
    expect(spec.gate.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`);
    expect(spec.gate.executionIntentRequired).toBe(true);
    expect(spec.gate.disableEnv).toBe('RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE');
    expect(spec.scriptPath).toBe(SCRIPT);
    expect(spec.parameters.required).toEqual(
      expect.arrayContaining([
        'amountInMinor', 'currency', 'beneficiaryName', 'beneficiaryAccountNumber',
        'beneficiarySortCode', 'reference', 'idempotencyKey', 'executionIntentObject',
      ]),
    );
    expect(spec.safety.idempotencyKeyRequired).toBe(true);
    expect(spec.safety.successInferenceProhibited).toBe(true);
  });

  test('handler enforces the authorization contract and no-self-issuance', () => {
    const src = readFileSync(resolve(ROOT, SCRIPT), 'utf8');
    expect(src).toContain(`RUNBOOK = "${RUNBOOK_ID}"`);
    expect(src).toContain('RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE');
    expect(src).toContain('authorizationReference');
    expect(src).toContain('approvedBy');
    expect(src).toContain('Idempotency-Key');
    expect(src).toContain('Tl-Signature');
    expect(src).toContain('/v3/payments');
    expect(src).toContain('secp521r1');
    // dryRun defaults true; live path requires explicit execute/dryRun=false
    expect(src).toContain('mode=DRY-RUN');
    // never infers success from an unparseable 2xx
    expect(src).toContain('state UNKNOWN, do not retry');
  });

  const python = spawnSync('python', ['--version'], { encoding: 'utf8' });
  const itIfPython = python.error ? test.skip : test;

  itIfPython('handler fails closed without the confirmation phrase', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: '',
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: '{}',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('FAIL-GATE');
  });

  itIfPython('handler fails closed on the kill switch', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: '{}',
      RUNBOOK_DISABLE_TRUELAYER_PAYMENT_INITIATE: 'true',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('kill switch');
  });

  itIfPython('handler fails closed without gate-issued authorization fields', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({
        amountInMinor: 100,
        currency: 'EUR',
        beneficiaryName: 'Test',
        beneficiaryAccountNumber: '12345678',
        beneficiarySortCode: '123456',
        reference: 'TEST-REF',
        idempotencyKey: '11111111-2222-3333-4444-555555555555',
        executionIntentObject: { intentId: 'unauthorised-intent' },
      }),
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('authorizationReference/approvedBy');
  });

  itIfPython('handler dry-runs with full parameters and never submits', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({
        amountInMinor: 100,
        currency: 'EUR',
        beneficiaryName: 'Test Beneficiary',
        beneficiaryAccountNumber: '12345678',
        beneficiarySortCode: '123456',
        reference: 'TEST-REF-001',
        idempotencyKey: '11111111-2222-3333-4444-555555555555',
        executionIntentObject: {
          authorizationReference: 'AUTH-TEST-001',
          approvedBy: 'test.approver',
        },
        dryRun: true,
      }),
      KORENET_PAYMENT_IDEMPOTENCY_PATH: join(tmpdir(), `idem-${RUNBOOK_ID}-test.jsonl`),
      TRUELAYER_CLIENT_ID: 'test-client-id',
      TRUELAYER_CLIENT_SECRET: 'test-secret',
      TRUELAYER_SIGNING_KEY_ID: 'test-kid',
      TRUELAYER_SIGNING_PRIVATE_KEY_PEM: 'test-pem',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(0);
    expect(res.stdout).toContain('mode=DRY-RUN');
    expect(res.stdout).toContain('"bankInstructionSent": false');
  });
});
