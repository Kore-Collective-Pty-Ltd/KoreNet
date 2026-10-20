import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const registry = readFileSync(resolve(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');

const RUNBOOK_ID = 'RB-ABNAMRO-SWIFT-INITIATE-001';
const SPEC_PATH = 'config/runbooks/rb-abnamro-swift-initiate-001.yaml';

describe('ABN AMRO SWIFT initiation registration (registration-only)', () => {
  test('is registered PENDING and disabled — no handler, no credential', () => {
    // Registration lives in the PENDING_SPEC_RUNBOOKS shadow table: executable
    // stays false until a reviewed handler and a bank-issued credential exist.
    const pending = index.slice(index.indexOf('const PENDING_SPEC_RUNBOOKS'));
    const pendingBlock = pending.slice(0, pending.indexOf(']).map('));
    expect(pendingBlock).toContain(RUNBOOK_ID);
    expect(pendingBlock).toContain(SPEC_PATH);

    // No dispatcher binding: the runbook must NOT appear in the script
    // registry until a reviewed handler lands with it.
    expect(registry).not.toContain(`'${RUNBOOK_ID}'`);
    expect(existsSync(resolve(ROOT, SPEC_PATH))).toBe(true);
  });

  test('spec binds the gated, fail-closed wire contract', () => {
    const spec = parse(readFileSync(resolve(ROOT, SPEC_PATH), 'utf8')) as Record<string, any>;
    expect(spec.runbookId).toBe(RUNBOOK_ID);
    expect(spec.risk).toBe('CRITICAL');
    expect(spec.registration.executable).toBe(false);
    expect(spec.registration.disabledForExecution).toBe(true);
    expect(spec.registration.implementationStatus).toBe('PENDING');
    expect(spec.gate.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`);
    expect(spec.gate.pnrPreflightRequired).toBe(true);
    expect(spec.gate.executionIntentRequired).toBe(true);
    expect(spec.gate.killSwitchBlocks).toBe(true);
    expect(spec.gate.disableEnv).toBe('RUNBOOK_DISABLE_ABNAMRO_SWIFT_INITIATE');
    // no credential is provisioned — the wire cannot run
    const required = spec.credentials.required as Array<Record<string, unknown>>;
    expect(required.length).toBeGreaterThan(0);
    expect(required.every((entry) => entry.provisioned === false)).toBe(true);
    // corridor truth: SBZA destination, SWIFT family — not PSD2
    expect(spec.channel.beneficiaryBankBic).toBe('SBZAZAJJ');
    expect(spec.channel.destinationCountry).toBe('ZA');
    expect(spec.safety.idempotencyKeyRequired).toBe(true);
    expect(spec.safety.successInferenceProhibited).toBe(true);
    expect(spec.authorizationContract.selfIssuanceProhibited).toBe(true);
    // output contract asserts nothing was sent
    expect(spec.outputContract.bankInstructionSent).toBe(false);
    expect(spec.outputContract.paymentOrSettlementTriggered).toBe(false);
  });
});
