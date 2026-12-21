import fs from 'node:fs';
import path from 'node:path';
import { runInNewContext } from 'node:vm';
import { transpileModule, ModuleKind } from 'typescript';
import { z } from 'zod';

const INDEX = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const REPO_ROOT = path.join(__dirname, '..', '..', '..');

function registrationBlock(): string {
  const start = INDEX.indexOf('runbookId: SOVEREIGN_CUTOVER_RUNBOOK_ID');
  expect(start).toBeGreaterThan(-1);
  return INDEX.slice(start, start + 1800);
}

function dispatcherBody(): string {
  const start = INDEX.indexOf('function dispatchSovereignCutoverV1');
  expect(start).toBeGreaterThan(-1);
  return INDEX.slice(start, INDEX.indexOf('\n}', start));
}

describe('sovereign-cutover-v1 registration', () => {
  test('is no longer in the blanket "no dispatcher bound" registration-only array', () => {
    expect(INDEX).not.toContain(
      "['sovereign-cutover-v1', 'Sovereign Cutover V1', 'CRITICAL', 'config/runbooks/sovereign-cutover-v1.yaml']",
    );
  });

  test('is registered executable, verification-only, and arming-gated', () => {
    const block = registrationBlock();
    expect(block).toContain("disabledForExecution: parseBooleanEnv('RUNBOOK_DISABLE_SOVEREIGN_CUTOVER', false)");
    expect(block).toContain('executable: true');
    expect(block).toContain('verificationOnly: true');
    expect(block).toContain('eligibleOnlyAfterArming: true');
    expect(block).toContain('executionIntentRequired: true');
    expect(block).toContain('movesMoney: false');
    expect(block).toContain("risk: 'CRITICAL'");
    expect(block).toContain("requiredParams: ['phase0Only', 'executionIntentObject']");
  });

  test('the spec it points at still declares the irreversible phase 2', () => {
    const spec = fs.readFileSync(
      path.join(REPO_ROOT, 'config', 'runbooks', 'sovereign-cutover-v1.yaml'),
      'utf8',
    );
    expect(spec).toContain('irreversible: true');
    expect(spec).toContain('confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1"');
  });
});

describe('dispatchSovereignCutoverV1 hardening', () => {
  function harness() {
    const spawn = jest.fn().mockReturnValue({ status: 0, stdout: '{}', stderr: '' });
    const environment = {
      SOVEREIGN_CUTOVER_SKIP_QUORUM: 'true',
      SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK: 'true',
      TEST_PRESERVED: 'preserved',
    };
    const compiled = transpileModule(`${dispatcherBody()}\n}\ndispatchSovereignCutoverV1;`, {
      compilerOptions: { module: ModuleKind.CommonJS },
    }).outputText;
    const dispatch = runInNewContext(compiled, {
      path, z, spawnSync: spawn, process: { env: environment }, REPO_ROOT: '/fixture',
      SOVEREIGN_CUTOVER_RUNBOOK_ID: 'sovereign-cutover-v1',
      SOVEREIGN_CUTOVER_ALLOWED_PARAMS: new Set(['phase0Only', 'executionIntentObject']),
      SOVEREIGN_CUTOVER_QUORUM_BYPASS_ENV: ['SOVEREIGN_CUTOVER_SKIP_QUORUM', 'SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK'],
    }) as (correlation: string, phrase: string, parameters: Record<string, unknown>) => { status: string };
    return { dispatch, spawn, environment };
  }

  const phrase = 'CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1';
  const parameters = { phase0Only: true, executionIntentObject: {
    runbookId: 'sovereign-cutover-v1', requestedAction: 'VERIFY_SOVEREIGN_CUTOVER_PHASE0',
    verificationOnly: true, movesMoney: false,
  } };

  test('spawns only phase zero and strips bypasses without mutating parent environment', () => {
    const { dispatch, spawn, environment } = harness();
    expect(dispatch('test-correlation', phrase, parameters).status).toBe('COMPLETED');
    expect(spawn).toHaveBeenCalledTimes(1);
    expect(spawn.mock.calls[0][1]).toEqual([
      path.join('/fixture', 'Scripts', 'sovereign_cutover_v1_runbook.py'),
      '--correlation-id', 'test-correlation', '--confirmation-phrase', phrase, '--phase0-only',
    ]);
    const child = spawn.mock.calls[0][2].env;
    expect(child.SOVEREIGN_CUTOVER_SKIP_QUORUM).toBeUndefined();
    expect(child.SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK).toBeUndefined();
    expect(child.TEST_PRESERVED).toBe('preserved');
    expect(environment.SOVEREIGN_CUTOVER_SKIP_QUORUM).toBe('true');
  });

  test.each(['executePhase2', 'executePhase3', 'phase3Only', 'ceoApproval', 'cfoApproval', 'genesisBlockHash'])(
    'rejects %s before spawning', key => {
      const { dispatch, spawn } = harness();
      expect(() => dispatch('test-correlation', phrase, { ...parameters, [key]: true })).toThrow();
      expect(spawn).not.toHaveBeenCalled();
    },
  );

  test('rejects bad confirmation, nonliteral phase zero and mismatched intent', () => {
    const { dispatch, spawn } = harness();
    expect(() => dispatch('test-correlation', 'wrong', parameters)).toThrow();
    for (const phase0Only of [false, 'true', 1, null]) {
      expect(() => dispatch('test-correlation', phrase, { ...parameters, phase0Only })).toThrow();
    }
    expect(() => dispatch('test-correlation', phrase, {
      ...parameters, executionIntentObject: { ...parameters.executionIntentObject, movesMoney: true },
    })).toThrow();
    expect(spawn).not.toHaveBeenCalled();
  });

  test('accepts only phase0Only and executionIntentObject', () => {
    expect(INDEX).toContain(
      "const SOVEREIGN_CUTOVER_ALLOWED_PARAMS = new Set(['phase0Only', 'executionIntentObject']);",
    );
  });

  test('refuses anything other than a phase 0 probe', () => {
    const body = dispatcherBody();
    expect(body).toContain("if (parameters['phase0Only'] !== true)");
    expect(body).toContain('Phases 1-3 are disabled pending a bound CEO/CFO quorum');
  });

  test('never forwards quorum, phase 2 or genesis-hash flags to the script', () => {
    const body = dispatcherBody();
    for (const flag of ['--execute-phase2', '--ceo-approval', '--cfo-approval', '--genesis-block-hash']) {
      expect(body).not.toContain(flag);
    }
    expect(body).toContain("'--phase0-only'");
  });

  test('strips the quorum and phase-2 bypass environment variables from the child process', () => {
    expect(INDEX).toContain("'SOVEREIGN_CUTOVER_SKIP_QUORUM',");
    expect(INDEX).toContain("'SOVEREIGN_CUTOVER_SKIP_PHASE2_CHECK',");
    expect(dispatcherBody()).toContain(
      'for (const key of SOVEREIGN_CUTOVER_QUORUM_BYPASS_ENV) delete childEnv[key];',
    );
  });

  test('the underlying script still derives quorum from bare booleans, which is why phases 1-3 stay closed', () => {
    const script = fs.readFileSync(
      path.join(REPO_ROOT, 'korenet_infrastructure', 'sovereign', 'sovereign_cutover_v1.py'),
      'utf8',
    );
    // If this stops being true the quorum has been rebound and the dispatcher can be widened.
    expect(script).toContain('quorum_ok = ceo_approval and cfo_approval');
    expect(script).toContain('SOVEREIGN_CUTOVER_SKIP_QUORUM');
  });
});
