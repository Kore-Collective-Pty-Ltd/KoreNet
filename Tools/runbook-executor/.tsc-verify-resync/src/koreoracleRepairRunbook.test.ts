import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-KOREORACLE-REPAIR-001.yaml'),
  'utf8',
);
const script = fs.readFileSync(
  path.join(root, 'Scripts', 'rb_koreoracle_repair_001.py'),
  'utf8',
);

describe('KoreOracle repair runbook registration', () => {
  test('registers, exposes, dispatches, and packages the gated repair', () => {
    expect(source).toContain("const KOREORACLE_REPAIR_RUNBOOK_ID = 'RB-KOREORACLE-REPAIR-001'");
    expect(source).toContain('runbookId: KOREORACLE_REPAIR_RUNBOOK_ID');
    expect(source).toContain('runbookId === KOREORACLE_REPAIR_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_koreoracle_repair_001.py')");
    expect(source).toContain('approvalEnvelopeRequired: true');
    expect(source).toContain('pnrPreflightRequired: true');
    expect(dockerfile).toContain('COPY Scripts/rb_koreoracle_repair_001.py');
    expect(dockerfile).toContain('COPY KoreOracle.Module/k8s.yaml');
    expect(dockerfile).toContain('COPY deploy/k8s/mcp-koreoracle/configmap.yaml');
    expect(dockerfile).toContain('COPY deploy/k8s/mcp-koreoracle/deployment.yaml');
    expect(dockerfile).toContain('COPY deploy/k8s/mcp-koreoracle/service.yaml');
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('Tier One identity');
    expect(script).toContain('WorkloadIdentityCredential');
    expect(script).toContain('KOREORACLE_GRAPH_CLIENT_ID');
    expect(script).not.toContain('DefaultAzureCredential');
    expect(script).toContain('https://graph.microsoft.com/.default');
    expect(script).not.toContain('"az",\n        "rest"');
  });
});
