import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('TyganPay tenant onboarding runbook registration', () => {
  const root = join(__dirname, '..', '..', '..');
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  const script = readFileSync(join(root, 'Scripts', 'rb_tyganpay_tenant_onboard_001.py'), 'utf8');
  const manifest = readFileSync(join(root, 'deploy', 'k8s', 'tyganpay-tenant.yaml'), 'utf8');
  const rbac = readFileSync(
    join(root, 'deploy', 'k8s', 'mcp-runbook-executor', 'rbac-tyganpay-tenant-onboard.yaml'),
    'utf8'
  );
  const runbookId = 'RB-TYGANPAY-TENANT-ONBOARD-001';

  it('registers the exact fail-closed execution contract', () => {
    expect(source).toContain(`const TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID = '${runbookId}'`);
    expect(source).toContain("parseBooleanEnv('RUNBOOK_DISABLE_TYGANPAY_TENANT_ONBOARD', false)");
    const start = source.indexOf("scriptPath: 'Scripts/rb_tyganpay_tenant_onboard_001.py'");
    const details = source.slice(start, start + 1800);
    expect(start).toBeGreaterThan(0);
    expect(details).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${runbookId}'`);
    expect(details).toContain('pnrPreflightRequired: true');
    expect(details).toContain('approvalEnvelopeRequired: true');
    expect(details).toContain('idempotent: true');
    expect(details).toContain('movesMoney: false');
  });

  it('packages and dispatches the fixed TyganPay assets', () => {
    const start = source.indexOf('} else if (runbookId === TYGANPAY_TENANT_ONBOARD_RUNBOOK_ID)');
    const dispatch = source.slice(start, start + 1600);
    expect(start).toBeGreaterThan(0);
    expect(dispatch).toContain("path.join('Scripts', 'rb_tyganpay_tenant_onboard_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
    expect(dockerfile).toContain('COPY Scripts/rb_tyganpay_tenant_onboard_001.py');
    expect(dockerfile).toContain('COPY deploy/k8s/tyganpay-tenant.yaml');
    expect(script).toContain('TOKEN_SCOPE = "api://korenet-production/.default"');
    expect(script).toContain('decode_jwt_part(parts[0]).get("alg") != "RS256"');
    expect(script).not.toContain('HS256');
  });

  it('enforces mTLS, immutable runtime, and scoped mutable resources', () => {
    expect(manifest).toContain('nginx.ingress.kubernetes.io/auth-tls-verify-client: "on"');
    expect(manifest).toContain('nginx.ingress.kubernetes.io/ssl-protocols: "TLSv1.3"');
    expect(manifest).toContain('"" $request_id;');
    expect(manifest).toContain('nginx@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10');
    expect(manifest).toContain('readOnlyRootFilesystem: true');
    expect(manifest).toContain('runAsNonRoot: true');
    expect(manifest).toContain('drop: ["ALL"]');
    expect(rbac).toContain('resourceNames: ["tyganpay-gateway"]');
    expect(rbac).not.toContain('resources: ["secrets"]');
  });
});
