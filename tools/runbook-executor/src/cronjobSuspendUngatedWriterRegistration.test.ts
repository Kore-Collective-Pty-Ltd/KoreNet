import fs from 'node:fs';
import path from 'node:path';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';

const root = path.resolve(__dirname, '..', '..', '..');
const read = (rel: string): string => fs.readFileSync(path.join(root, rel), 'utf8');
const manifest = read('Tools/runbook-executor/runtime-payload-manifest.txt').replace(/\r\n/g, '\n');
const stager = read('Scripts/deploy/stage-runbook-executor-context.ps1');
const spec = read('config/runbooks/RB-CRONJOB-SUSPEND-UNGATED-WRITER-001.yaml');
const script = read('Scripts/rb_cronjob_suspend_ungated_writer_001.py');
const rbac = read('deploy/k8s/mcp-runbook-executor/rbac-cronjob-suspend-ungated-writer.yaml')
  .split('\n')
  .filter((line) => !line.trimStart().startsWith('#'))
  .join('\n');

const manifestEntry = (rel: string): string => `${rel}|${rel}`;

describe('RB-CRONJOB-SUSPEND-UNGATED-WRITER-001 registration', () => {
  test('is registered and packages the handler, spec and scale-instruction gate', () => {
    expect(SCRIPT_RUNBOOK_SCRIPTS['RB-CRONJOB-SUSPEND-UNGATED-WRITER-001']).toBe(
      'Scripts/rb_cronjob_suspend_ungated_writer_001.py',
    );
    for (const rel of [
      'Scripts/rb_cronjob_suspend_ungated_writer_001.py',
      'config/runbooks/RB-CRONJOB-SUSPEND-UNGATED-WRITER-001.yaml',
      // Both CronJob suspend runbooks import this gate at runtime.
      'Scripts/scale_instruction_gate.py',
      // The gate reads instructions from the image, so the owner instruction ships too.
      'config/scale-control/instructions/SCALE-LICK-AUTOFIX-SUSPEND-001.json',
    ]) {
      expect(manifest.split('\n')).toContain(manifestEntry(rel));
      expect(fs.existsSync(path.join(root, rel))).toBe(true);
    }
    expect(stager).toContain('"Scripts/rb_cronjob_suspend_ungated_writer_001.py"');
    expect(stager).toContain(
      'Copy-RepoPath "config/runbooks/RB-CRONJOB-SUSPEND-UNGATED-WRITER-001.yaml"',
    );
  });

  test('spec keeps the governed non-financial, dry-run-first contract', () => {
    expect(spec).toContain(
      'confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-CRONJOB-SUSPEND-UNGATED-WRITER-001"',
    );
    for (const field of [
      'movesMoney: false',
      'pnrPreflightRequired: true',
      'approvalEnvelopeRequired: true',
      'executionIntentRequired: true',
      'scaleInstructionRequired: true',
      'dryRunByDefault: true',
      'broadSelectorAllowed: false',
    ]) {
      expect(spec).toContain(field);
    }
  });

  test('handler is pinned to the two lick-autofix CronJobs', () => {
    expect(script).toContain('("korenet", "lick-autofix")');
    expect(script).toContain('("korenet", "korenet-akskoreneet-lick-autofix")');
    expect(script).toContain('load_instruction(');
    expect(script).toContain('assert_target_allowed(');
  });

  test('RBAC grants only get/patch on exactly those CronJobs', () => {
    expect(rbac).toContain('kind: Role\n');
    expect(rbac).not.toContain('ClusterRole');
    expect(rbac).toContain('namespace: korenet\n');
    expect(rbac).toContain('resources: ["cronjobs"]');
    expect(rbac).toContain('verbs: ["get", "patch"]');
    expect(rbac).toMatch(/resourceNames:\n\s+- lick-autofix\n\s+- korenet-akskoreneet-lick-autofix\n/);
    expect(rbac).not.toMatch(/"\*"|delete|create|list/);
    expect(rbac).toContain('name: mcp-runbook-executor-sa');
  });
});
