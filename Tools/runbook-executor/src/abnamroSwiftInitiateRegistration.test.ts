import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const registry = readFileSync(resolve(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');

const RUNBOOK_ID = 'RB-ABNAMRO-SWIFT-INITIATE-001';
const SPEC_PATH = 'config/runbooks/rb-abnamro-swift-initiate-001.yaml';
const SCRIPT = 'Scripts/rb_abnamro_swift_initiate_001.py';

const FULL_PARAMS = JSON.stringify({
  dryRun: true,
  amountInMinor: 250000,
  currency: 'EUR',
  beneficiaryName: 'Kore Treasury SBZA',
  beneficiaryAccountNumber: '10277185279',
  beneficiaryBic: 'SBZAZAJJ',
  reference: 'KORE-TREASURY-001',
  idempotencyKey: 'e2e-abnamro-swift-test-0001',
  executionIntentObject: {
    authorizationReference: 'AUTH-TEST-001',
    approvedBy: 'test.approver',
  },
});

describe('ABN AMRO SWIFT initiation runbook binding', () => {
  test('is fully registered (real handler, not registration-only pending)', () => {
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
    expect(block).toContain('RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE');
    expect(registry).toContain(`'${RUNBOOK_ID}': '${SCRIPT}'`);
    // no longer a PENDING_SPEC shadow
    const pending = index.slice(index.indexOf('const PENDING_SPEC_RUNBOOKS'));
    const pendingBlock = pending.slice(0, pending.indexOf(']).map('));
    expect(pendingBlock).not.toContain(RUNBOOK_ID);
    expect(existsSync(resolve(ROOT, SPEC_PATH))).toBe(true);
    expect(existsSync(resolve(ROOT, SCRIPT))).toBe(true);
  });

  test('spec binds the gated wire contract and the corridor truth', () => {
    const spec = parse(readFileSync(resolve(ROOT, SPEC_PATH), 'utf8')) as Record<string, any>;
    expect(spec.runbookId).toBe(RUNBOOK_ID);
    expect(spec.risk).toBe('CRITICAL');
    expect(spec.registration.registered).toBe(true);
    expect(spec.registration.executable).toBe(true);
    expect(spec.registration.implementationStatus).toBe('READY');
    expect(spec.scriptPath).toBe(SCRIPT);
    expect(spec.gate.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`);
    expect(spec.gate.pnrPreflightRequired).toBe(true);
    expect(spec.gate.executionIntentRequired).toBe(true);
    expect(spec.gate.killSwitchBlocks).toBe(true);
    expect(spec.gate.disableEnv).toBe('RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE');
    expect(spec.parameters.required).toEqual(
      expect.arrayContaining([
        'amountInMinor', 'currency', 'beneficiaryName', 'beneficiaryAccountNumber',
        'beneficiaryBic', 'reference', 'idempotencyKey', 'executionIntentObject',
      ]),
    );
    // corridor truth: SBZA destination via SWIFT wire — not PSD2
    expect(spec.channel.beneficiaryBankBic).toBe('SBZAZAJJ');
    expect(spec.channel.destinationCountry).toBe('ZA');
    expect(spec.channel.messageFamily).toBe('pain.001.001.03');
    // the bank-issued credential honestly stays unprovisioned
    const required = spec.credentials.required as Array<Record<string, unknown>>;
    expect(required.every((entry) => entry.provisioned === false)).toBe(true);
    expect(spec.safety.idempotencyKeyRequired).toBe(true);
    expect(spec.safety.successInferenceProhibited).toBe(true);
    expect(spec.safety.ambiguousResponseMeansUnknown).toBe(true);
    expect(spec.authorizationContract.selfIssuanceProhibited).toBe(true);
  });

  test('handler builds a real pain.001 and enforces the authorization contract', () => {
    const src = readFileSync(resolve(ROOT, SCRIPT), 'utf8');
    expect(src).toContain(`RUNBOOK = "${RUNBOOK_ID}"`);
    expect(src).toContain('RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE');
    expect(src).toContain('authorizationReference');
    expect(src).toContain('approvedBy');
    expect(src).toContain('pain.001.001.03');
    expect(src).toContain('EndToEndId');
    expect(src).toContain('SBZAZAJJ');
    expect(src).toContain('ABNANL2A');
    expect(src).toContain('Idempotency-Key');
    expect(src).toContain('load_key_and_certificates');
    // live path requires explicit dryRun=false; tests opt in explicitly
    expect(src).toContain('mode=DRY-RUN');
    // a 2xx without a bank reference is UNKNOWN, never inferred success
    expect(src).toContain('wire state UNKNOWN, do not retry');
    // absent bank credential is a hard refusal on the live leg
    expect(src).toContain('no bank-issued mTLS');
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
      RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE: 'true',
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
        beneficiaryBic: 'SBZAZAJJ',
        reference: 'TEST-REF',
        idempotencyKey: 'e2e-abnamro-swift-test-0001',
        executionIntentObject: { intentId: 'unauthorised-intent' },
      }),
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('authorizationReference/approvedBy');
  });

  itIfPython('handler refuses a beneficiary outside the bound corridor', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: FULL_PARAMS.replace('SBZAZAJJ', 'DEUTDEFF'),
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('beneficiaryBic');
  });

  itIfPython('handler dry-runs with full parameters and never transmits', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({ ...JSON.parse(FULL_PARAMS), dryRun: true }),
      KORENET_PAYMENT_IDEMPOTENCY_PATH: join(tmpdir(), `idem-${RUNBOOK_ID}-test.jsonl`),
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(0);
    expect(res.stdout).toContain('mode=DRY-RUN');
    expect(res.stdout).toContain('"bankInstructionSent": false');
    expect(res.stdout).toContain('"instructionSha256"');
    expect(res.stdout).toContain('"transportCredential": "ABSENT"');
  });

  itIfPython('handler live leg fails closed with no bank-issued mTLS credential', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({
        ...JSON.parse(FULL_PARAMS),
        dryRun: false,
      }),
      ABN_AMRO_API_BASE_URL: 'https://api.example.invalid',
      ABN_AMRO_H2H_TRANSPORT_CERT_PFX: '',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expect(res.status).toBe(2);
    expect(res.stderr).toContain('no bank-issued mTLS');
  });
});
