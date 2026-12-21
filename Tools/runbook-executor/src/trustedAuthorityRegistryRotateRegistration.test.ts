import fs from 'node:fs';
import path from 'node:path';

const repoRoot = path.resolve(__dirname, '..', '..', '..');
const indexSource = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
const dockerfile = fs.readFileSync(path.join(repoRoot, 'Tools', 'runbook-executor', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(
    repoRoot,
    'config',
    'runbooks',
    'RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml',
  ),
  'utf8',
);

describe('trusted authority registry rotation registration', () => {
  it('registers the recovery contract without an executable dispatcher', () => {
    expect(indexSource).toContain(
      "const TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID =\n  'RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001';",
    );
    expect(indexSource).toContain(
      'runbookId: TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID',
    );
    expect(indexSource).toContain("executionPath: 'registration-only'");
    expect(indexSource).toContain("implementationStatus: 'BLOCKED_IMPLEMENTATION_NOT_BUILT'");
    expect(indexSource).not.toContain(
      'runbookId === TRUSTED_AUTHORITY_REGISTRY_ROTATE_RUNBOOK_ID',
    );
    expect(dockerfile).toContain(
      'COPY config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml ./config/runbooks/RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml',
    );
  });

  it('requires independent bootstrap and forbids private key export', () => {
    expect(spec).toContain('status: REGISTERED_BOOTSTRAP_REQUIRED');
    expect(spec).toContain('executable: false');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('privateKeyExportAllowed: false');
    expect(spec).toContain('mutableFields: [publicKeyPem]');
    expect(spec).toContain('dispatcherBound: false');
  });

  it('records the disproven circularity without unblocking execution', () => {
    // The premise was retired on evidence, so it must stay visible as superseded
    // rather than be deleted, and retiring it must not relax any control.
    expect(spec).toContain('supersededReason:');
    expect(spec).toContain('status: BLOCKED_IMPLEMENTATION_NOT_BUILT');
    expect(spec).not.toContain('status: BLOCKED_CIRCULAR_AUTHORITY_RECOVERY');
    expect(spec).toContain('required: true');
    expect(spec).toContain('executable: false');
    expect(spec).toContain('directExecutionSupported: false');
    expect(spec).toContain('dispatcherBound: false');
    expect(spec).toContain('risk: CRITICAL');
    expect(indexSource).toContain("executable: false");
  });
});