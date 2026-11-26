import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
const freeze = fs.readFileSync(path.join(__dirname, 'changeFreeze.ts'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml'),
  'utf8',
);

describe('OMEGA control-plane build-only registration', () => {
  it('registers and packages the governed build without a rollout path', () => {
    expect(source).toContain("'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001'");
    expect(source).toContain('RUNBOOK_DISABLE_OMEGA_CONTROL_PLANE_IMAGE_BUILD');
    expect(source).toContain("path.join('Scripts', 'rb_omega_control_plane_image_build_001.py')");
    expect(source).toContain("implementationStatus: 'READY'");
    const rolloutStart = source.indexOf('runbookId: OMEGA_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID');
    const rolloutRegistration = source.slice(rolloutStart, rolloutStart + 1800);
    expect(rolloutStart).toBeGreaterThan(0);
    expect(rolloutRegistration).toContain('disabledForExecution: true');
    expect(rolloutRegistration).toContain('executable: false');
    expect(rolloutRegistration).toContain("executionPath: 'registration-only'");
    expect(source).not.toContain("path.join('Scripts', 'rb_omega_control_plane_rollout_001.py')");
    expect(dockerfile).toContain(
      'COPY Scripts/rb_omega_control_plane_image_build_001.py ./Scripts/rb_omega_control_plane_image_build_001.py',
    );
    expect(freeze).toContain("'RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001'");
  });

  it('requires immutable supply-chain evidence and forbids deployment', () => {
    expect(spec).toContain('deploymentPerformed: false');
    expect(spec).toContain('exactCurrentMainRequired: true');
    expect(spec).toContain('governedDispatcherActor: korenet-mcp-github[bot]');
    expect(spec).toContain('immutableActionCommitPinsRequired: true');
    expect(spec).toContain('immutableDigestReceiptRequired: true');
    expect(spec).toContain('spdxSbomRequired: true');
    expect(spec).toContain('githubBuildProvenanceRequired: true');
    expect(spec).toContain('cryptographicProvenanceVerificationRequired: true');
  });
});
