import fs from 'node:fs';
import path from 'node:path';
import { evaluateChangeFreeze } from './changeFreeze';

const root = path.resolve(__dirname, '../../..');
const runbookId = 'RB-APPROVAL-RESTORE-IMAGE-BUILD-001';
const read = (file: string): string => fs.readFileSync(path.join(root, file), 'utf8');

test('recovery build is registered behind existing approval and arming gates', () => {
  const index = read('Tools/runbook-executor/src/index.ts');
  const start = index.indexOf('runbookId: APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID');
  expect(start).toBeGreaterThan(0);
  const registration = index.slice(start, index.indexOf('\n  },', start));
  expect(registration).toContain('eligibleOnlyAfterArming: true');
  expect(registration).toContain('executionIntentRequired: true');
  expect(registration).toContain('movesMoney: false');
  expect(registration).toContain('setsCustomerVisible: false');
  expect(registration).toContain('RUNBOOK_DISABLE_APPROVAL_RESTORE_IMAGE_BUILD');
  expect(index).toContain('runbookId === APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID');
  expect(index).toContain("path.join('Scripts', 'rb_approval_restore_image_build_001.py')");
  const dispatchStart = index.indexOf('} else if (runbookId === APPROVAL_RESTORE_IMAGE_BUILD_RUNBOOK_ID)');
  const dispatch = index.slice(dispatchStart, index.indexOf('} else if', dispatchStart + 1));
  expect(dispatch).toContain('await dispatchSimplePythonRunbookAsync(');
  expect(dispatch).toContain('confirmationPhrase, runbookId, parameters, 7_380_000');
  expect(dispatch).toContain('korenet-infrastructure-errors');
  expect(index).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
  const spec = read(`config/runbooks/${runbookId}.yaml`);
  for (const field of ['approvalEnvelopeRequired: true', 'pnrPreflightRequired: true', 'dryRunByDefault: false', 'amendedBy: owner-directive-2026-11-22', 'executablePosture: live-production', 'deploysResources: false']) {
    expect(spec).toContain(field);
  }
});

test('recovery adapter and manifest are included in both packaging paths', () => {
  const dockerfile = read('Tools/runbook-executor/Dockerfile');
  const staging = read('Scripts/deploy/stage-runbook-executor-context.ps1');
  for (const file of ['Scripts/rb_approval_restore_image_build_001.py', `config/runbooks/${runbookId}.yaml`]) {
    expect(dockerfile).toContain(`COPY ${file}`);
    expect(staging).toContain(`Copy-RepoPath "${file}"`);
    expect(fs.existsSync(path.join(root, file))).toBe(true);
  }
  expect(dockerfile).toContain('Scripts/rb_globalpipelines_image_build_001.py');
});

test('build integration does not add a change-freeze exemption', () => {
  expect(evaluateChangeFreeze(runbookId, 'true').allowed).toBe(false);
});
