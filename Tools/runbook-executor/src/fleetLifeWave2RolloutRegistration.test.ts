import { existsSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = resolve(__dirname, '..', '..', '..');
const specPath = 'config/runbooks/RB-FLEET-LIFE-WAVE2-ROLLOUT-001.yaml';

describe('fleet LIFE wave-2 scoped rollout registration', () => {
  test('spec is reclassified OUTDATED with live evidence instead of shipping a regressive implementation', () => {
    expect(existsSync(resolve(root, specPath))).toBe(true);
    const spec = readFileSync(resolve(root, specPath), 'utf8');
    expect(spec).toContain('status: OUTDATED');
    expect(spec).toContain('implementationStatus: NOT_IMPLEMENTED_SUPERSEDED');
    expect(spec).toContain('cdf39d0474263eb85459a544a4d2928ef71e4608d99e79d41262fd390b7feca0');
    expect(spec).toContain('ccdde73f693610082b24a69c9c614d3c10f9c447467296bdecf51e41e774ba8d');
    expect(spec).toContain('LICK_HMAC_KEY');
  });

  test('no executor registration or dispatch wires the superseded rollout', () => {
    const index = readFileSync(resolve(__dirname, 'index.ts'), 'utf8');
    expect(index).not.toContain('FLEET_LIFE_WAVE2_ROLLOUT_RUNBOOK_ID');
    expect(index).not.toContain('rb_fleet_life_wave2_rollout_001.py');
    expect(existsSync(resolve(root, 'Scripts/rb_fleet_life_wave2_rollout_001.py'))).toBe(false);
  });
});
