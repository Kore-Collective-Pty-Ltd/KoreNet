import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');

describe('OMEGA control-plane runbook registrations', () => {
  test.each([
    ['RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001', 'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml'],
    ['RB-OMEGA-CONTROL-PLANE-ROLLOUT-001', 'RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml'],
  ])('registers governed %s', (runbookId, specName) => {
    const spec = fs.readFileSync(
      path.join(root, 'config', 'runbooks', specName),
      'utf8',
    );
    expect(source).toContain(`'${runbookId}'`);
    expect(spec).toContain(`runbookId: ${runbookId}`);
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain(
      runbookId.endsWith('IMAGE-BUILD-001')
        ? 'executionPath: python-script'
        : 'executionPath: registration-only',
    );
  });

  test('binds build-only execution and keeps Argo rollout disabled', () => {
    expect(source).toContain('runbookId: OMEGA_CONTROL_PLANE_IMAGE_BUILD_RUNBOOK_ID');
    expect(source).toContain('runbookId: OMEGA_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID');
    expect(source).toContain('RUNBOOK_DISABLE_OMEGA_CONTROL_PLANE_IMAGE_BUILD');
    expect(source).toContain("path.join('Scripts', 'rb_omega_control_plane_image_build_001.py')");
    expect(source).toContain("implementationStatus: 'READY'");
    expect(source).toContain("implementationStatus: 'PENDING'");
    expect(source).toContain('direct Kubernetes image mutation is prohibited');
  });
});
