// Script handlers that read argparse flags instead of KORENET_* environment variables.
const CLI_ARGV_SCRIPT_RUNBOOKS: Record<string, { supportsSourcePins: boolean }> = {
  'RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001': { supportsSourcePins: true },
  'RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001': { supportsSourcePins: true },
  'RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001': { supportsSourcePins: true },
  'RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001': { supportsSourcePins: false },
};

export function scriptRunbookCliArgs(
  runbookId: string,
  correlationId: string,
  confirmationPhrase: string,
  parameters: Record<string, unknown>
): string[] {
  const spec = CLI_ARGV_SCRIPT_RUNBOOKS[runbookId];
  if (!spec) return [];
  const args = ['--correlation-id', correlationId, '--confirmation-phrase', confirmationPhrase];
  if (parameters.execute === true) args.push('--execute');
  if (spec.supportsSourcePins) {
    if (typeof parameters.sourceSha === 'string') args.push('--source-sha', parameters.sourceSha);
    if (typeof parameters.scriptSha256 === 'string') args.push('--script-sha256', parameters.scriptSha256);
  }
  return args;
}
