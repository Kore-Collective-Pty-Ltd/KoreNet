import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parse } from 'yaml';

const ROOT = resolve(__dirname, '..', '..', '..');
const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
const registry = readFileSync(resolve(__dirname, 'scriptRunbookRegistry.ts'), 'utf8');

const RUNBOOK_ID = 'RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001';
const SPEC_PATH = 'config/runbooks/rb-emp001-january-payroll-stdbank-treasury-001.yaml';
const SCRIPT = 'Scripts/execute_emp001_january_payroll_stdbank_treasury.py';

describe('EMP-001 Standard Bank treasury runbook binding', () => {
  test('is registered but blocked — bound script is retired', () => {
    const registration = index.slice(index.indexOf(`runbookId: '${RUNBOOK_ID}'`));
    expect(registration).not.toBe(index);
    const block = registration.slice(0, 2_800);
    expect(block).toContain(`specPath: '${SPEC_PATH}'`);
    expect(block).toContain("executionPath: 'registration-only'");
    expect(block).toContain('executable: false');
    expect(block).toContain('disabledForExecution: true');
    expect(block).toContain('directExecutionSupported: false');
    expect(block).toContain('movesMoney: true');
    expect(block).toContain('setsCustomerVisible: true');
    expect(block).toContain('pnrPreflightRequired: true');
    expect(block).toContain('approvalEnvelopeRequired: true');
    expect(block).toContain('idempotent: true');
    expect(block).toContain("risk: 'CRITICAL'");
    expect(block).toContain("registrationStatus: 'ACTIVE'");
    expect(block).toContain("implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT'");
    expect(block).not.toContain(`scriptPath: '${SCRIPT}'`);
    // retired script must not stay dispatchable through the script registry
    expect(registry).not.toContain(`'${RUNBOOK_ID}': '${SCRIPT}'`);
    // no longer a PENDING_SPEC shadow
    const pending = index.slice(index.indexOf('const PENDING_SPEC_RUNBOOKS'));
    const pendingBlock = pending.slice(0, pending.indexOf(']).map('));
    expect(pendingBlock).not.toContain(RUNBOOK_ID);
    expect(existsSync(resolve(ROOT, SPEC_PATH))).toBe(true);
    expect(existsSync(resolve(ROOT, SCRIPT))).toBe(true);
  });

  test('spec binds the blocked retired-script contract', () => {
    const spec = parse(readFileSync(resolve(ROOT, SPEC_PATH), 'utf8')) as Record<string, any>;
    expect(spec.runbookId).toBe(RUNBOOK_ID);
    expect(spec.status).toBe('BLOCKED');
    expect(spec.confirmationPhrase).toBe(`CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`);
<<<<<<< origin/main
    // The bound script is deliberately retired (PostgreSQL-era); the spec
    // records the blocked posture until a KoreNetProd port is separately
    // reviewed — there is intentionally no live money path today.
    expect(spec.status).toBe('BLOCKED');
    expect(spec.scriptPath).toBeNull();
    expect(spec.contract.executablePosture).toBe('blocked-retired-bound-script');
    expect(spec.parameters.required).toEqual(
      expect.arrayContaining(['approvalTicket', 'koreId', 'uetr', 'amount', 'currency', 'payPeriod']),
    );
    expect(spec.guardrails.prohibited).toEqual(
      expect.arrayContaining([expect.stringMatching(/ASSUMED_FULL_BANK_CREDIT/i)]),
    );
  });

  test('handler is retired fail-closed and retains the documented gated contract', () => {
    const src = readFileSync(resolve(ROOT, SCRIPT), 'utf8');
    // Retired at import (2026-11-22 audit remediation): dispatch fails closed.
    expect(src).toContain('raise RuntimeError("RETIRED: PostgreSQL-era tool');
    expect(src).toContain('KoreNetProd (Azure SQL) is authoritative');
    expect(src).toContain(`RUNBOOK_ID = "${RUNBOOK_ID}"`);
    // Provenance contract surface still documented in the retired module.
    expect(src).toContain('Default mode is');
    expect(src).toContain('DRY-RUN');
    expect(src).toContain('/api/v1/bank/transfer');
    expect(src).toContain('Idempotency-Key');
    expect(src).toContain('KORENET_STDBANK_CREDIT_CONFIRMATION');
    expect(src).toContain('payeApprovalTicket');
    // never self-asserts credit from internal state
    expect(src).toContain('ASSUMED_FULL_BANK_CREDIT');
    expect(src).toContain('KMIRROR');
    // full variant signature surface
    for (const variant of ['omegafinal', 'omegafull', 'omega777', 'omnivision', 'korechain', 'escrow-smart-contract']) {
      expect(src).toContain(`"${variant}"`);
    }
=======
    expect(spec.contract.executablePosture).toBe('blocked-retired-bound-script');
    expect(spec.contract.movesMoney).toBe(true);
    expect(spec.contract.pnrPreflightRequired).toBe(true);
    expect(spec.contract.approvalEnvelopeRequired).toBe(true);
    expect(spec.contract.executionIntentRequired).toBe(true);
    expect(spec.phases.preflight.forbids).toEqual(
      expect.arrayContaining([
        expect.stringMatching(/kmirror_derived_fiat_visibility/i),
        expect.stringMatching(/assumed_full_bank_credit/i),
      ]),
    );
  });

  test('handler is a retired stub — fails before any live contract applies', () => {
    const src = readFileSync(resolve(ROOT, SCRIPT), 'utf8');
    expect(src).toContain('RETIRED: PostgreSQL-era tool');
    expect(src).toContain('KoreNetProd (Azure SQL) is authoritative');
    expect(src.indexOf('RETIRED: PostgreSQL-era tool')).toBeLessThan(src.indexOf('def main'));
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
  });

  const python = spawnSync('python', ['--version'], { encoding: 'utf8' });
  const itIfPython = python.error ? test.skip : test;

  const expectRetired = (res: ReturnType<typeof spawnSync>) => {
    expect(res.error).toBeUndefined();
    expect(res.status).toBe(1);
    expect(String(res.stderr)).toContain('RETIRED: PostgreSQL-era tool');
    expect(String(res.stderr)).toContain('KoreNetProd (Azure SQL) is authoritative');
    expect(String(res.stdout).trim()).toBe('');
  };

  itIfPython('retired handler fails before processing the confirmation phrase', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: '',
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: '{}',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expectRetired(res);
  });

  itIfPython('retired handler cannot be reopened with confirmation or a preflight override', () => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      KORENET_RUNBOOK_PARAMETERS: '{}',
      PNR_PREFLIGHT_DISABLED: 'true',
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expectRetired(res);
  });

  itIfPython.each([true, false])('retired handler rejects fully populated dryRun=%s without submission', dryRun => {
    const env = {
      ...process.env,
      KORENET_RUNBOOK_ID: RUNBOOK_ID,
      KORENET_CONFIRMATION_PHRASE: `CONFIRM RUNBOOK EXECUTION: ${RUNBOOK_ID}`,
      KORENET_CORRELATION_ID: 'test-correlation',
      PNR_PREFLIGHT_DISABLED: 'true',
      KORENET_API_URL: 'http://127.0.0.1:1',
      PNR_PREFLIGHT_URL: 'http://127.0.0.1:1',
      KORENET_RUNBOOK_PARAMETERS: JSON.stringify({
        approvalTicket: 'APR-TEST',
        koreId: 'kore-test',
        uetr: '11111111-2222-3333-4444-555555555555',
        amount: 9530500.0,
        currency: 'ZAR',
        payPeriod: '2026-01',
        dryRun,
      }),
    };
    const res = spawnSync('python', [resolve(ROOT, SCRIPT)], { env, encoding: 'utf8' });
    expectRetired(res);
  });
});
