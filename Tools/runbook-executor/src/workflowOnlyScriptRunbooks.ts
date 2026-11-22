// Bootstrap handlers that run only from their GitHub Actions workflow: they
// need an `az login` session (absent from the executor image) and their
// execution gate requires the workflow's runner, actor and ref.
const WORKFLOW_ONLY_SCRIPT_RUNBOOKS: Record<string, string> = {
  'RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001': '.github/workflows/executor-graph-authorization-bootstrap.yml',
  'RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001': '.github/workflows/executor-graph-user-read-bootstrap.yml',
  'RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001': '.github/workflows/executor-servicebus-authorization-bootstrap.yml',
  'RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001': '.github/workflows/runbook-executor-graph-identity.yml',
};

export function workflowOnlyScriptRunbookWorkflow(runbookId: string): string | undefined {
  return WORKFLOW_ONLY_SCRIPT_RUNBOOKS[runbookId];
}
