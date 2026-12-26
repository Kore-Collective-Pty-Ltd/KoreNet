import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('Matilda workflow registration and packaging', () => {
  const root = join(__dirname, '..', '..', '..');
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  const script = readFileSync(join(root, 'Scripts/rb_matilda_onboarding_001.py'), 'utf8');

  it.each(['TENANT-PROVISION', 'WELCOME-PUBLISH'])('registers %s with the unchanged executor gates', (operation) => {
    const id = `RB-MATILDA-${operation}-001`;
    expect(source).toContain(`'${id}'`);
    expect(source).toContain(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${id}'`);
    const start = source.indexOf(`confirmationPhrase: 'CONFIRM RUNBOOK EXECUTION: ${id}'`);
    const contract = source.slice(start, start + 1200);
    expect(contract).toContain('pnrPreflightRequired: true');
    expect(contract).toContain('approvalEnvelopeRequired: true');
    expect(contract).toContain('movesMoney: false');
    expect(contract).toContain('autoRollbackOnFailure: false');
    expect(readFileSync(join(root, `config/runbooks/${id}.yaml`), 'utf8')).toContain('IMPLEMENTED_PENDING_DEPLOYMENT');
  });

  it('dispatches only through the shared Python executor and audits failures', () => {
    const start = source.indexOf('} else if (runbookId === MATILDA_TENANT_PROVISION_RUNBOOK_ID');
    expect(start).toBeGreaterThan(0);
    const dispatch = source.slice(start, start + 1300);
    expect(dispatch).toContain('dispatchSimplePythonRunbook(');
    expect(dispatch).toContain("path.join('Scripts', 'rb_matilda_onboarding_001.py')");
    expect(dispatch).toContain("event: 'RUNBOOK_EXECUTION_FAILED'");
  });

  it('ships the handler, approved ZIP and blob SDK', () => {
    expect(dockerfile).toContain('COPY Scripts/rb_matilda_onboarding_001.py');
    expect(dockerfile).toContain('azure-storage-blob');
    expect(dockerfile).toContain('COPY deliverables/matilda/KoreNation_Matilda_Melanie_Welcome_Pack_20260910T011955Z.zip');
    expect(script).toContain('overwrite=False');
    expect(script).toContain('MATILDA_WELCOME_STORAGE_ACCOUNT');
    expect(script).not.toContain('kubectl');
  });
});
