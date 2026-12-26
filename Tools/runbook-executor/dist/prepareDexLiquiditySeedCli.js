"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.parseDexCliArgs = parseDexCliArgs;
exports.runDexPreparationCli = runDexPreparationCli;
const node_fs_1 = require("node:fs");
const zod_1 = require("zod");
const dexLiquiditySeedWorkflow_1 = require("./dexLiquiditySeedWorkflow");
const contextSchema = zod_1.z.object({
    correlationId: zod_1.z.string().uuid(), causationId: zod_1.z.string().uuid(), tenantId: zod_1.z.string().uuid(),
});
const usage = 'Usage: prepare:dex --mode prepare|verify --input <proposal.json> [--rpc-config <rpc.json>]';
function parseDexCliArgs(args) {
    const options = {};
    for (let index = 0; index < args.length; index += 2) {
        const name = args[index];
        const value = args[index + 1];
        if (!['--mode', '--input', '--rpc-config'].includes(name)
            || !value || value.startsWith('--') || Object.hasOwn(options, name))
            throw new Error(usage);
        options[name] = value;
    }
    const mode = options['--mode'];
    if ((mode !== 'prepare' && mode !== 'verify') || !options['--input']
        || (mode === 'verify' && !options['--rpc-config'])
        || (mode === 'prepare' && options['--rpc-config']))
        throw new Error(usage);
    return { mode, inputPath: options['--input'], rpcPath: options['--rpc-config'] };
}
function readJson(path) {
    if (!(0, node_fs_1.statSync)(path).isFile() || (0, node_fs_1.statSync)(path).size > 1024 * 1024) {
        throw new Error('Input must be a JSON file no larger than 1 MiB');
    }
    return JSON.parse((0, node_fs_1.readFileSync)(path, 'utf8'));
}
/** stdout is a review bundle only; failures are structured stderr with nonzero exit. */
async function runDexPreparationCli(args, io = { stdout: text => process.stdout.write(text), stderr: text => process.stderr.write(text) }, dependencies = { readJson, fetcher: fetch, clock: () => new Date() }) {
    let context;
    let stage = 'arguments';
    try {
        const options = parseDexCliArgs(args);
        stage = 'input';
        const input = dependencies.readJson(options.inputPath);
        context = contextSchema.parse(input);
        stage = 'preparation';
        // Validate proposal before even loading an RPC configuration.
        if (options.mode === 'verify') {
            await (0, dexLiquiditySeedWorkflow_1.runDexLiquiditySeedWorkflow)(input, 'prepare', {}, dependencies.clock);
        }
        stage = options.mode === 'verify' ? 'rpc-verification' : 'preparation';
        const readers = options.rpcPath
            ? (0, dexLiquiditySeedWorkflow_1.createDexReaders)(dependencies.readJson(options.rpcPath), dependencies.fetcher) : {};
        const report = await (0, dexLiquiditySeedWorkflow_1.runDexLiquiditySeedWorkflow)(input, options.mode, readers, dependencies.clock);
        io.stdout(JSON.stringify(report, null, 2) + '\n');
        return 0;
    }
    catch (error) {
        // Zod/ABI/network exceptions may contain input or endpoint data. Emit only safe diagnostics.
        io.stderr(JSON.stringify({
            eventType: 'dex.liquidity.review.failed', ...context, stage,
            code: 'DEX_REVIEW_FAILED',
            message: error instanceof dexLiquiditySeedWorkflow_1.DexReadOnlyRpcError ? error.message : stage === 'arguments' ? usage
                : `DEX review failed at ${stage}; check proposal schema, evidence freshness and read-only RPC configuration`,
            validationIssues: error instanceof zod_1.z.ZodError
                ? error.issues.map(issue => ({ path: issue.path, code: issue.code })) : undefined,
            signed: false, submitted: false, executionAuthorized: false,
            auditDelivery: 'NOT_ATTEMPTED_LOCAL_STDERR_ONLY',
        }) + '\n');
        return 1;
    }
}
if (require.main === module) {
    void runDexPreparationCli(process.argv.slice(2)).then(code => { process.exitCode = code; });
}
//# sourceMappingURL=prepareDexLiquiditySeedCli.js.map