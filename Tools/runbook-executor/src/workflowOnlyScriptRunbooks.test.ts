import { existsSync } from 'fs';
import * as path from 'path';
import { SCRIPT_RUNBOOK_SCRIPTS } from './scriptRunbookRegistry';
import { workflowOnlyScriptRunbookWorkflow } from './workflowOnlyScriptRunbooks';

const repoRoot = path.resolve(__dirname, '../../..');
const workflowOnly = [
  'RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001',
  'RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001',
  'RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001',
  'RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001',
];

describe('workflowOnlyScriptRunbookWorkflow', () => {
  it.each(workflowOnly)('maps %s to an existing workflow', (runbookId) => {
    const workflow = workflowOnlyScriptRunbookWorkflow(runbookId);
    expect(workflow).toBeDefined();
    expect(existsSync(path.join(repoRoot, workflow!))).toBe(true);
    expect(SCRIPT_RUNBOOK_SCRIPTS[runbookId]).toBeDefined();
  });

  it('leaves environment-driven script runbooks executable', () => {
    expect(workflowOnlyScriptRunbookWorkflow('RB-VAULT-RECON-BACKFILL-001')).toBeUndefined();
  });

  it('registers workflow-only runbooks as disabled for executor dispatch', () => {
    const index = require('fs').readFileSync(path.join(__dirname, 'index.ts'), 'utf8') as string;
    expect(index).toContain('const workflowPath = workflowOnlyScriptRunbookWorkflow(runbookId);');
    expect(index).toContain('disabledForExecution: workflowPath !== undefined,');
  });
});
