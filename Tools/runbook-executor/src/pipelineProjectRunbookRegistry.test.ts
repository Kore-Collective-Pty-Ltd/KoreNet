import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('Pipeline Project one-install registry', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8').replace(/\r\n/g, '\n');
  const dockerfile = readFileSync(join(__dirname, '..', 'Dockerfile'), 'utf8');
  const manifest = JSON.parse(
    readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'pipeline-project-one-install.json'),
      'utf8'
    )
  ) as { runbooks: Array<{ id: string }> };
  const registrationReceipt = JSON.parse(
    readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'pipeline-project-registration-receipt.json'),
      'utf8'
    )
  ) as Record<string, unknown>;

  const registry = (() => {
    const start = source.indexOf(
      'const PIPELINE_PROJECT_INDEX_RUNBOOKS: RunbookRegistration[] = ['
    );
    expect(start).toBeGreaterThan(0);
    const end = source.indexOf('].map(([runbookId, title])', start);
    expect(end).toBeGreaterThan(start);
    return source.slice(start, end);
  })();

  it('registers every canonical manifest runbook exactly once', () => {
    expect(manifest.runbooks).toHaveLength(20);

    for (const runbook of manifest.runbooks) {
      const matches = registry.match(new RegExp(`'${runbook.id}'`, 'g')) ?? [];
      expect(matches).toHaveLength(1);
    }
  });

  it('lists and resolves the Pipeline Project registry group', () => {
    expect(source).toContain('...PIPELINE_PROJECT_INDEX_RUNBOOKS');
    expect(source).toContain(
      'PIPELINE_PROJECT_INDEX_RUNBOOKS.find(\n    (runbook) => runbook.runbookId === runbookId'
    );
  });

  it('binds every indexed runbook to verification-only readiness', () => {
    const mapStart = source.indexOf('].map(([runbookId, title])', registry.length);
    const mapping = source.slice(mapStart, mapStart + 1000);

    expect(mapping).toContain('disabledForExecution: false');
    expect(mapping).toContain('executable: true');
    expect(mapping).toContain('verificationOnly: true');
    expect(mapping).toContain("executionPath: 'pipeline-project-readiness'");
    expect(mapping).toContain("requiredParams: ['executionIntentObject']");
    expect(mapping).toContain('directExecutionSupported: true');
    expect(mapping).toContain('movesMoney: false');
    expect(mapping).toContain('setsCustomerVisible: false');
    expect(mapping).toContain("implementationStatus: 'READY'");
    expect(mapping).toContain("specPath: 'config/pipeline-project-one-install.json'");
    expect(source).toContain(
      'PIPELINE_PROJECT_INDEX_RUNBOOKS.some((runbook) => runbook.runbookId === runbookId)'
    );
    expect(source).toContain('result = executePipelineProjectReadiness({');
    expect(dockerfile).toContain(
      'COPY config/pipeline-project-one-install.json ./config/pipeline-project-one-install.json'
    );
    expect(dockerfile).toContain(
      'COPY config/pipeline-project-runtime-evidence.json ./config/pipeline-project-runtime-evidence.json'
    );
    expect(dockerfile).toContain(
      'COPY config/pipeline-project-operational-evidence.json ./config/pipeline-project-operational-evidence.json'
    );
    expect(dockerfile).toContain(
      'COPY config/pipeline-project-registration-receipt.json ./config/pipeline-project-registration-receipt.json'
    );
  });

  it('retains every required registration output', () => {
    for (const field of [
      'manifestContentHash',
      'registrationReceiptId',
      'auditId',
      'correlationId',
      'registeredVersion',
      'registeredAt',
      'registeredBy',
      'verificationOutcome',
    ]) {
      expect(registrationReceipt[field]).toBeTruthy();
    }
  });
});
