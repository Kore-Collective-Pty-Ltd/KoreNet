import { existsSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const runbookId = 'RB-FLEET-LIFE-WAVE2-ROLLOUT-001';
const scriptPath = 'Scripts/rb_fleet_life_wave2_rollout_001.py';
const specPath = 'config/runbooks/RB-FLEET-LIFE-WAVE2-ROLLOUT-001.yaml';

describe('superseded fleet LIFE wave-2 rollout', () => {
  test('keeps the spec as an outdated, non-executable record only', () => {
    expect(existsSync(resolve(root, specPath))).toBe(true);
    const spec = readFileSync(resolve(root, specPath), 'utf8');
    expect(spec).toContain(`runbookId: ${runbookId}`);
    expect(spec).toContain('status: OUTDATED');
    expect(spec).toContain('implementationStatus: NOT_IMPLEMENTED_SUPERSEDED');
    expect(spec).toContain('Executing the runbook as written would regress production images');
    expect(existsSync(resolve(root, scriptPath))).toBe(false);
  });

  test('keeps executor registration, dispatch, and payload packaging unwired', () => {
    const index = readFileSync(join(__dirname, 'index.ts'), 'utf8');
    const payload = readFileSync(resolve(root, 'Tools/runbook-executor/runtime-payload-manifest.txt'), 'utf8');
    const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');

    expect(index).not.toContain('FLEET_LIFE_WAVE2_ROLLOUT_RUNBOOK_ID');
    expect(index).not.toContain(runbookId);
    expect(index).not.toContain(scriptPath);
    for (const source of [payload, dockerfile, stager]) {
      expect(source).not.toContain(scriptPath);
      expect(source).not.toContain(specPath);
      expect(source).not.toContain('services/teams-inbound-responder/k8s/deployment.yaml');
    }
  });
});
