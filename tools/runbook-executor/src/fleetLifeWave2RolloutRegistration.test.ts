import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const runbookId = 'RB-FLEET-LIFE-WAVE2-ROLLOUT-001';
const scriptPath = 'Scripts/rb_fleet_life_wave2_rollout_001.py';
const specPath = 'config/runbooks/RB-FLEET-LIFE-WAVE2-ROLLOUT-001.yaml';

describe('fleet LIFE wave-2 scoped rollout registration', () => {
  test('ships the fixed script, spec, and reviewed manifests in the executor payload', () => {
    expect(existsSync(resolve(root, scriptPath))).toBe(true);
    expect(existsSync(resolve(root, specPath))).toBe(true);
    const payload = readFileSync(resolve(root, 'Tools/runbook-executor/runtime-payload-manifest.txt'), 'utf8');
    const dockerfile = readFileSync(resolve(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');
    const stager = readFileSync(resolve(root, 'Scripts/deploy/stage-runbook-executor-context.ps1'), 'utf8');
    for (const path of [
      scriptPath,
      specPath,
      'deploy/k8s/livinci-orchestrator.yaml',
      'deploy/k8s/qsm-relay.yaml',
      'services/teams-inbound-responder/k8s/deployment.yaml',
    ]) {
      expect(payload).toContain(`${path}|${path}`);
      expect(stager).toContain(path);
    }
    expect(dockerfile).toContain(`COPY ${scriptPath} /payload/${scriptPath}`);
  });

  test('registers both catalog surfaces and the gated Python dispatch branch', () => {
    const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
    expect(index).toContain(`const FLEET_LIFE_WAVE2_ROLLOUT_RUNBOOK_ID = '${runbookId}'`);
    expect(index.match(/runbookId: FLEET_LIFE_WAVE2_ROLLOUT_RUNBOOK_ID/g)).toHaveLength(2);
    expect(index).toContain(`scriptPath: '${scriptPath}'`);
    expect(index).toContain(`path.join('Scripts', 'rb_fleet_life_wave2_rollout_001.py')`);
    expect(index).toContain('RUNBOOK_DISABLE_FLEET_LIFE_WAVE2_ROLLOUT');
  });

  test('binds exact immutable wave-2 digests and constrains mutation scope', () => {
    const script = readFileSync(resolve(root, scriptPath), 'utf8');
    const spec = readFileSync(resolve(root, specPath), 'utf8');
    for (const digest of [
      '6809c6e357542f13842bbf2def990f9439636b61a3f5f9a08dd639182ee29b3c',
      '1178eec8d8ceefbf7bb1b9dfb908bc4d69de7f75038e0e6d149eb743d4dbe9bb',
      '949380ab6560d617bb382ec615eda31b5425f0c6a6f24adbd78ceb677b4f11ba',
    ]) {
      expect(script).toContain(digest);
      expect(spec).toContain(digest);
    }
    expect(script).toContain('"--type=strategic"');
    expect(script).not.toContain('SecretProviderClass');
    expect(spec).toContain('patchType: strategic-merge');
    expect(spec).toContain('- secretProviderClass');
    expect(spec).toContain('- ingress');
  });
});
