import { readFileSync } from 'node:fs';
import { join } from 'node:path';

describe('Pipeline Project one-install registry', () => {
  const source = readFileSync(join(__dirname, 'index.ts'), 'utf8');
  const manifest = JSON.parse(
    readFileSync(
      join(__dirname, '..', '..', '..', 'config', 'pipeline-project-one-install.json'),
      'utf8'
    )
  ) as { runbooks: Array<{ id: string }> };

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

  it('keeps every indexed runbook registration-only and fail-closed', () => {
    const mapStart = source.indexOf('].map(([runbookId, title])', registry.length);
    const mapping = source.slice(mapStart, mapStart + 1000);

    expect(mapping).toContain('disabledForExecution: true');
    expect(mapping).toContain('executable: false');
    expect(mapping).toContain('directExecutionSupported: false');
    expect(mapping).toContain('movesMoney: false');
    expect(mapping).toContain("implementationStatus: 'PENDING'");
    expect(mapping).toContain("specPath: 'config/pipeline-project-one-install.json'");
  });
});
