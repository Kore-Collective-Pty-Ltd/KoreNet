import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const executor = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'src', 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.join(root, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
const staging = fs.readFileSync(path.join(root, 'Scripts', 'deploy', 'stage-runbook-executor-context.ps1'), 'utf8');

for (const [runbookId, constant] of [
  ['RB-KOREVAULTS-IMAGE-BUILD-001', 'KOREVAULTS_IMAGE_BUILD_RUNBOOK_ID'],
  ['RB-KOREVAULTS-ROLLOUT-001', 'KOREVAULTS_ROLLOUT_RUNBOOK_ID'],
  ['RB-MTLS-TRUST-BUNDLE-ROTATE-001', 'MTLS_TRUST_BUNDLE_ROTATE_RUNBOOK_ID'],
]) {
  test(`${runbookId} is active and dispatched`, () => {
    expect(executor).toContain(`const ${constant}`);
    expect(executor).toContain(`runbookId === ${constant}`);
  });
}

test('KoreVaults adapters are packaged and staged', () => {
  for (const script of [
    'rb_korevaults_image_build_001.py',
    'rb_korevaults_rollout_001.py',
    'rb_mtls_trust_bundle_rotate_001.py',
  ]) {
    expect(dockerfile).toContain(`Scripts/${script}`);
    expect(staging).toContain(script);
  }
  for (const spec of [
    'RB-KOREVAULTS-IMAGE-BUILD-001.yaml',
    'RB-KOREVAULTS-ROLLOUT-001.yaml',
    'RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml',
  ]) {
    expect(dockerfile).toContain(spec);
    expect(staging).toContain(spec);
  }
  for (const manifestFile of [
    'certificate.yaml',
    'deployment.yaml',
    'service.yaml',
    'ingress.yaml',
  ]) {
    expect(dockerfile).toContain(`COPY deploy/k8s/mcp-korevaults/${manifestFile}`);
  }
  expect(staging).toContain('Copy-RepoPath "deploy/k8s/mcp-korevaults" -Recurse');
  for (const manifest of [
    'certificate.yaml',
    'deployment.yaml',
    'service.yaml',
    'ingress.yaml',
  ]) {
    expect(fs.existsSync(path.join(root, 'deploy', 'k8s', 'mcp-korevaults', manifest))).toBe(true);
  }
});
