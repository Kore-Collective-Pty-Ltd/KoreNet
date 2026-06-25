import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { randomUUID } from 'node:crypto';
import fs from 'node:fs';

type CliArgs = {
  endpoint: string;
  fallbackEndpoint?: string;
  runbookId: string;
  confirmationPhrase: string;
  correlationId: string;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  parameters: Record<string, unknown>;
};

type InvokeSuccess = {
  endpoint: string;
  runbookId: string;
  correlationId: string;
  result: unknown;
};

const DEFAULT_PRODUCTION_ENDPOINT = 'https://mcp-runbook-executor.korenet.cloud/mcp';
const DEFAULT_LOCAL_ENDPOINT = 'http://localhost:9094/mcp';

function isTransientSessionError(error: unknown): boolean {
  const msg = error instanceof Error ? error.message : String(error);
  return /Session not found|streamable http error/i.test(msg);
}

function parseArgs(argv: string[]): CliArgs {
  const args = new Map<string, string>();
  const positionals: string[] = [];

  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith('--')) {
      positionals.push(token);
      continue;
    }

    const key = token.slice(2);
    const value = argv[i + 1];
    if (!value || value.startsWith('--')) {
      throw new Error(`Missing value for --${key}`);
    }

    args.set(key, value);
    i += 1;
  }

  const endpoint =
    args.get('endpoint') ??
    positionals[0] ??
    process.env['RUNBOOK_MCP_PRODUCTION_ENDPOINT'] ??
    process.env['RUNBOOK_MCP_ENDPOINT'] ??
    DEFAULT_PRODUCTION_ENDPOINT;
  const fallbackEndpoint =
    args.get('fallback-endpoint') ??
    process.env['RUNBOOK_MCP_FALLBACK_ENDPOINT'] ??
    (endpoint === DEFAULT_PRODUCTION_ENDPOINT ? DEFAULT_LOCAL_ENDPOINT : undefined);
  const runbookId = args.get('runbook-id') ?? positionals[1];
  if (!runbookId) {
    throw new Error('Missing required --runbook-id');
  }

  const confirmationPhrase =
    args.get('confirmation-phrase') ??
    positionals[2] ??
    `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;

  const correlationId = args.get('correlation-id') ?? positionals[3] ?? randomUUID();
  const severityArg = (args.get('severity') ?? positionals[5] ?? 'HIGH').toUpperCase();
  if (!['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].includes(severityArg)) {
    throw new Error(`Invalid --severity: ${severityArg}`);
  }

  const paramsFile = args.get('parameters-file');
  const paramsRaw =
    paramsFile !== undefined
      ? fs.readFileSync(paramsFile, 'utf8')
      : (args.get('parameters-json') ?? positionals[4] ?? '{}');
  let parameters: Record<string, unknown>;
  try {
    const parsed = JSON.parse(paramsRaw) as unknown;
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      throw new Error('parameters-json must be a JSON object');
    }
    parameters = parsed as Record<string, unknown>;
  } catch (error: unknown) {
    throw new Error(
      `Invalid --parameters-json value: ${error instanceof Error ? error.message : String(error)}`
    );
  }

  return {
    endpoint,
    fallbackEndpoint,
    runbookId,
    confirmationPhrase,
    correlationId,
    severity: severityArg as CliArgs['severity'],
    parameters,
  };
}

async function invokeRunbookOnce(cli: CliArgs, endpoint: string): Promise<InvokeSuccess> {
  const client = new Client({
    name: 'runbook-invoker',
    version: '1.0.0',
  });

  const transport = new StreamableHTTPClientTransport(new URL(endpoint));

  await client.connect(transport);

  try {
    const tools = await client.listTools();
    const hasExecute = tools.tools.some((tool) => tool.name === 'runbooks.execute');
    if (!hasExecute) {
      throw new Error('runbooks.execute tool is not exposed by the target MCP endpoint');
    }

    const result = await client.callTool({
      name: 'runbooks.execute',
      arguments: {
        runbookId: cli.runbookId,
        parameters: cli.parameters,
        confirmationPhrase: cli.confirmationPhrase,
        correlationId: cli.correlationId,
        severity: cli.severity,
      },
    });

    return {
      endpoint,
      runbookId: cli.runbookId,
      correlationId: cli.correlationId,
      result,
    };
  } finally {
    await transport.close();
  }
}

async function main(): Promise<void> {
  const cli = parseArgs(process.argv.slice(2));
  const endpointsToTry = [cli.endpoint, cli.fallbackEndpoint].filter(
    (value, index, arr): value is string => Boolean(value) && arr.indexOf(value) === index
  );

  let lastError: unknown;
  for (let i = 0; i < endpointsToTry.length; i += 1) {
    const endpoint = endpointsToTry[i];
    const shouldRetrySameEndpoint = i === 0;

    try {
      const output = await invokeRunbookOnce(cli, endpoint);
      process.stdout.write(JSON.stringify(output, null, 2) + '\n');
      return;
    } catch (error: unknown) {
      lastError = error;

      if (shouldRetrySameEndpoint && isTransientSessionError(error)) {
        try {
          const output = await invokeRunbookOnce(cli, endpoint);
          process.stdout.write(JSON.stringify(output, null, 2) + '\n');
          return;
        } catch (retryError: unknown) {
          lastError = retryError;
          const retryMsg = retryError instanceof Error ? retryError.message : String(retryError);
          process.stderr.write(
            `[invokeRunbook] endpoint ${endpoint} failed after retry (${retryMsg}). ` +
              (i + 1 < endpointsToTry.length ? 'Trying fallback endpoint.\n' : 'No fallback endpoint available.\n')
          );
        }
      }
    }
  }

  throw lastError;
}

main().catch((error: unknown) => {
  process.stderr.write(
    `[invokeRunbook] ${error instanceof Error ? error.message : String(error)}\n`
  );
  process.exit(1);
});
