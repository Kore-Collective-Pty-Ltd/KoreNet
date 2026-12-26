import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-MICROSOFT-FABRIC-E2E-001.yaml'),
  'utf8',
);

describe('Microsoft Fabric E2E runbook registration', () => {
  test('registers, exposes, dispatches, and packages all rollout artifacts', () => {
    expect(source).toContain("const MICROSOFT_FABRIC_E2E_RUNBOOK_ID = 'RB-MICROSOFT-FABRIC-E2E-001'");
    expect(source).toContain('runbookId: MICROSOFT_FABRIC_E2E_RUNBOOK_ID');
    expect(source).toContain('runbookId === MICROSOFT_FABRIC_E2E_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_microsoft_fabric_e2e_001.py')");
    expect(source).toContain('approvalEnvelopeRequired: true');
    expect(source).toContain('pnrPreflightRequired: true');
    for (const required of [
      'COPY Scripts/rb_microsoft_fabric_e2e_001.py',
      'COPY config/runbooks/RB-MICROSOFT-FABRIC-E2E-001.yaml',
      'COPY infra/microsoft-fabric-integration/main.bicep',
      'COPY infra/microsoft-fabric-integration/main.bicepparam',
      'COPY MicrosoftFabric.Integration.Module/k8s.yaml',
    ]) {
      expect(dockerfile).toContain(required);
    }
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
  });
});
