import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('RB-KORETRADEX-GITOPS-PREPARE-001 integration', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const root = join(__dirname, '..', '..', '..');
  const dockerfile = readFileSync(join(root, 'Tools/runbook-executor/Dockerfile'), 'utf8');

  it('remains disabled by default and requires reviewed baseline parameters', () => {
    const start = source.indexOf('runbookId: KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID');
    const registration = source.slice(start, source.indexOf('\n  },', start));
    expect(registration).toContain("parseBooleanEnv('RUNBOOK_DISABLE_KORETRADEX_GITOPS_PREPARE', true)");
    expect(registration).toContain('executionIntentRequired: true');
    expect(registration).toContain('eligibleOnlyAfterArming: true');
    expect(registration).toContain("requiredParams: ['action', 'operationId', 'snapshot', 'snapshotSha256', 'executionIntentObject']");
  });

  it('packages the dispatcher, shared planner and reviewable spec', () => {
    expect(dockerfile).toContain('COPY Scripts/rb_koretradex_gitops_prepare_001.py');
    expect(dockerfile).toContain('COPY Scripts/prepare_koretradex_gitops.py');
    expect(dockerfile).toContain('COPY config/runbooks/RB-KORETRADEX-GITOPS-PREPARE-001.yaml');
    expect(source).toContain("path.join('Scripts', 'rb_koretradex_gitops_prepare_001.py')");
  });

  it('reports pending preparation separately from cutover', () => {
    const start = source.indexOf('runbookId === KORETRADEX_GITOPS_PREPARE_RUNBOOK_ID');
    const handler = source.slice(start, source.indexOf('\n    } else if', start));
    expect(handler).toContain('await dispatchSimplePythonRunbookAsync(');
    expect(handler).toContain('WAITING_FOR_APPLICATIONSET');
    expect(handler).toContain('No ingress deletion or production cutover was performed.');
    expect(handler).toContain('korenet-infrastructure-errors');
  });
});
