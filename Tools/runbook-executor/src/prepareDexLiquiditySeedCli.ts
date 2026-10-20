import { readFileSync, statSync } from 'node:fs';
import { z } from 'zod';
import { createDexReaders, DexReadOnlyRpcError, runDexLiquiditySeedWorkflow } from './dexLiquiditySeedWorkflow';

const contextSchema = z.object({
  correlationId: z.string().uuid(), causationId: z.string().uuid(), tenantId: z.string().uuid(),
});
const usage = 'Usage: prepare:dex --mode prepare|verify --input <proposal.json> [--rpc-config <rpc.json>]';

export function parseDexCliArgs(args: string[]) {
  const options: Record<string, string> = {};
  for (let index = 0; index < args.length; index += 2) {
    const name = args[index];
    const value = args[index + 1];
    if (!['--mode', '--input', '--rpc-config'].includes(name)
      || !value || value.startsWith('--') || Object.hasOwn(options, name)) throw new Error(usage);
    options[name] = value;
  }
  const mode = options['--mode'];
  if ((mode !== 'prepare' && mode !== 'verify') || !options['--input']
    || (mode === 'verify' && !options['--rpc-config'])
    || (mode === 'prepare' && options['--rpc-config'])) throw new Error(usage);
  return { mode, inputPath: options['--input'], rpcPath: options['--rpc-config'] } as const;
}

function readJson(path: string): unknown {
  if (!statSync(path).isFile() || statSync(path).size > 1024 * 1024) {
    throw new Error('Input must be a JSON file no larger than 1 MiB');
  }
  return JSON.parse(readFileSync(path, 'utf8'));
}

type CliIo = { stdout(text: string): void; stderr(text: string): void };

/** stdout is a review bundle only; failures are structured stderr with nonzero exit. */
export async function runDexPreparationCli(
  args: string[],
  io: CliIo = { stdout: text => process.stdout.write(text), stderr: text => process.stderr.write(text) },
  dependencies = { readJson, fetcher: fetch, clock: () => new Date() },
): Promise<number> {
  let context: z.infer<typeof contextSchema> | undefined;
  let stage = 'arguments';
  try {
    const options = parseDexCliArgs(args);
    stage = 'input';
    const input = dependencies.readJson(options.inputPath);
    context = contextSchema.parse(input);
    stage = 'preparation';
    // Validate proposal before even loading an RPC configuration.
    if (options.mode === 'verify') {
      await runDexLiquiditySeedWorkflow(input, 'prepare', {}, dependencies.clock);
    }
    stage = options.mode === 'verify' ? 'rpc-verification' : 'preparation';
    const readers = options.rpcPath
      ? createDexReaders(dependencies.readJson(options.rpcPath), dependencies.fetcher) : {};
    const report = await runDexLiquiditySeedWorkflow(input, options.mode, readers, dependencies.clock);
    io.stdout(JSON.stringify(report, null, 2) + '\n');
    return 0;
  } catch (error) {
    // Zod/ABI/network exceptions may contain input or endpoint data. Emit only safe diagnostics.
    io.stderr(JSON.stringify({
      eventType: 'dex.liquidity.review.failed', ...context, stage,
      code: 'DEX_REVIEW_FAILED',
      message: error instanceof DexReadOnlyRpcError ? error.message : stage === 'arguments' ? usage
        : `DEX review failed at ${stage}; check proposal schema, evidence freshness and read-only RPC configuration`,
      validationIssues: error instanceof z.ZodError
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
