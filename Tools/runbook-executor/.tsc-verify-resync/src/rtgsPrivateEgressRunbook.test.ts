import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(__dirname, '..', '..', '..');
const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
const spec = fs.readFileSync(
  path.join(root, 'config', 'runbooks', 'RB-RTGS-PRIVATE-EGRESS-001.yaml'),
  'utf8',
);

describe('private RTGS egress runbook registration', () => {
  test('registers the governed non-financial rollout and packages immutable artifacts', () => {
    expect(source).toContain(
      "const RTGS_PRIVATE_EGRESS_RUNBOOK_ID = 'RB-RTGS-PRIVATE-EGRESS-001'",
    );
    expect(source).toContain('runbookId: RTGS_PRIVATE_EGRESS_RUNBOOK_ID');
    expect(source).toContain('runbookId === RTGS_PRIVATE_EGRESS_RUNBOOK_ID');
    expect(source).toContain("path.join('Scripts', 'rb_rtgs_private_egress_001.py')");
    for (const required of [
      'COPY Scripts/rb_rtgs_private_egress_001.py',
      'COPY config/runbooks/RB-RTGS-PRIVATE-EGRESS-001.yaml',
      'COPY infra/generated/rtgs-private-egress.json',
      'COPY infra/generated/rtgs-private-egress.prod.parameters.json',
      'COPY RTGSConnector.Module/k8s.yaml',
    ]) {
      expect(dockerfile).toContain(required);
    }
    expect(spec).toContain('movesMoney: false');
    expect(spec).toContain('approvalEnvelopeRequired: true');
    expect(spec).toContain('pnrPreflightRequired: true');
    expect(spec).toContain('neverDeletePreExistingResources: true');
  });
});
