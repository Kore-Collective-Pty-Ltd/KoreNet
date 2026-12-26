"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.scriptRunbookLiveWorkflow = scriptRunbookLiveWorkflow;
exports.scriptRunbookCliArgs = scriptRunbookCliArgs;
// Script handlers that read argparse flags instead of KORENET_* environment variables.
// Their live path is bound to a dedicated GitHub workflow; the executor runs dry runs only.
const CLI_ARGV_SCRIPT_RUNBOOKS = {
    'RB-EXECUTOR-GRAPH-AUTHORIZATION-BOOTSTRAP-001': {
        supportsSourcePins: true, liveWorkflow: 'executor-graph-authorization-bootstrap.yml',
    },
    'RB-EXECUTOR-GRAPH-USER-READ-BOOTSTRAP-001': {
        supportsSourcePins: true, liveWorkflow: 'executor-graph-user-read-bootstrap.yml',
    },
    'RB-EXECUTOR-SERVICEBUS-AUTHORIZATION-BOOTSTRAP-001': {
        supportsSourcePins: true, liveWorkflow: 'executor-servicebus-authorization-bootstrap.yml',
    },
    'RB-RUNBOOK-EXECUTOR-GRAPH-IDENTITY-001': {
        supportsSourcePins: false, liveWorkflow: 'runbook-executor-graph-identity.yml',
    },
};
function scriptRunbookLiveWorkflow(runbookId) {
    return CLI_ARGV_SCRIPT_RUNBOOKS[runbookId]?.liveWorkflow;
}
function scriptRunbookCliArgs(runbookId, correlationId, confirmationPhrase, parameters) {
    const spec = CLI_ARGV_SCRIPT_RUNBOOKS[runbookId];
    if (!spec)
        return [];
    const args = ['--correlation-id', correlationId, '--confirmation-phrase', confirmationPhrase];
    if (parameters.execute === true)
        args.push('--execute');
    if (spec.supportsSourcePins) {
        if (typeof parameters.sourceSha === 'string')
            args.push('--source-sha', parameters.sourceSha);
        if (typeof parameters.scriptSha256 === 'string')
            args.push('--script-sha256', parameters.scriptSha256);
    }
    return args;
}
//# sourceMappingURL=scriptRunbookCli.js.map