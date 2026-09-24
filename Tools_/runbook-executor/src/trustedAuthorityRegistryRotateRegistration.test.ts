import fs from 'node:fs';
import path from 'node:path';

const repoRoot = path.resolve(__dirname, '..', '..', '..');
const indexSource = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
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
    expect(indexSource).toContain("implementationStatus: 'BLOCKED_CIRCULAR_AUTHORITY_RECOVERY'");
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
});