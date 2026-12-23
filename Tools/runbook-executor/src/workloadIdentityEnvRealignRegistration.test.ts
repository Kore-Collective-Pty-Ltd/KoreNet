import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import {
  workloadIdentityEnvRealignRegistration,
  WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID,
  WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT,
} from './workloadIdentityEnvRealignRegistration';

const root = resolve(__dirname, '..', '..', '..');

test('workload identity realignment registration is active, non-financial and gated', () => {
  expect(workloadIdentityEnvRealignRegistration({})).toMatchObject({
    runbookId: WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID,
    registered: true,
    disabledForExecution: false,
    executable: true,
    executionPath: 'python-script',
    movesMoney: false,
    pnrPreflightRequired: true,
    approvalEnvelopeRequired: true,
    registrationStatus: 'ACTIVE',
    implementationStatus: 'READY',
  });
  expect(workloadIdentityEnvRealignRegistration({
    RUNBOOK_DISABLE_WORKLOAD_IDENTITY_ENVREALIGN: 'true',
  }).disabledForExecution).toBe(true);
});

test('workload identity implementation, spec, registry and dispatch are wired', () => {
  expect(existsSync(join(root, WORKLOAD_IDENTITY_ENVREALIGN_SCRIPT))).toBe(true);
  const spec = readFileSync(join(root, 'config/runbooks/RB-WORKLOAD-IDENTITY-ENV-REALIGN-001.yaml'), 'utf8');
  expect(spec).toContain('runbookId: RB-WORKLOAD-IDENTITY-ENV-REALIGN-001');
  expect(spec).toContain('korenet-akskoreneet-banks');
  const index = readFileSync(join(root, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  expect(index.match(/\.\.\.workloadIdentityEnvRealignRegistration\(\)/g)).toHaveLength(2);
  expect(index).toContain('runbookId === WORKLOAD_IDENTITY_ENVREALIGN_RUNBOOK_ID');
  const manifest = readFileSync(join(root, 'Tools/runbook-executor/runtime-payload-manifest.txt'), 'utf8');
  expect(manifest).toContain('Scripts/rb_workload_identity_env_realign_001.py');
});
