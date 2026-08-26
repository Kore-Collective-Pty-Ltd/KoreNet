import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(__dirname, '../../..');

describe('KorePulse governed runbook registration', () => {
  const index = fs.readFileSync(path.join(ROOT, 'Tools/runbook-executor/src/index.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.join(ROOT, 'Tools/runbook-executor/Dockerfile'), 'utf8');

  it('registers separately gated build and rollout contracts', () => {
    expect(index).toContain("const KOREPULSE_IMAGE_BUILD_RUNBOOK_ID = 'RB-KOREPULSE-IMAGE-BUILD-001'");
    expect(index).toContain("const KOREPULSE_ROLLOUT_RUNBOOK_ID = 'RB-KOREPULSE-ROLLOUT-001'");
    expect(index).toContain("RUNBOOK_DISABLE_KOREPULSE_IMAGE_BUILD");
    expect(index).toContain("RUNBOOK_DISABLE_KOREPULSE_ROLLOUT");
    expect(index).toContain("confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-IMAGE-BUILD-001'");
    expect(index).toContain("confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: RB-KOREPULSE-ROLLOUT-001'");
    expect(index).toContain("pnrPreflightRequired: true");
    expect(index).toContain("approvalEnvelopeRequired: true");
  });

  it('dispatches only the exact reviewed scripts', () => {
    expect(index).toContain("path.join('Scripts', 'rb_korepulse_image_build_001.py')");
    expect(index).toContain("path.join('Scripts', 'rb_korepulse_rollout_001.py')");
  });

  it('packages scripts, specs, and the root chart in the executor image', () => {
    expect(dockerfile).toContain('COPY Scripts/rb_korepulse_image_build_001.py');
    expect(dockerfile).toContain('COPY Scripts/rb_korepulse_rollout_001.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-KOREPULSE-IMAGE-BUILD-001.yaml');
    expect(dockerfile).toContain('COPY config/runbooks/RB-KOREPULSE-ROLLOUT-001.yaml');
    expect(dockerfile).toContain('COPY Infrastructure/helm/korenet-umbrella/charts/korepulse');
  });
});