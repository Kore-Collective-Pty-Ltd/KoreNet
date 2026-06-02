import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { randomUUID } from 'node:crypto';

type CliArgs = {
  endpoint: string;
  runbookId: string;
  confirmationPhrase: string;
  correlationId: string;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  parameters: Record<string, unknown>;
};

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
    process.env['RUNBOOK_MCP_ENDPOINT'] ??
    'http://localhost:9094/mcp';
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

  const paramsRaw = args.get('parameters-json') ?? positionals[4] ?? '{}';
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
    runbookId,
    confirmationPhrase,
    correlationId,
    severity: severityArg as CliArgs['severity'],
    parameters,
  };
}

async function main(): Promise<void> {
  const cli = parseArgs(process.argv.slice(2));

  const client = new Client({
    name: 'runbook-invoker',
    version: '1.0.0',
  });

  const transport = new StreamableHTTPClientTransport(new URL(cli.endpoint));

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

    process.stdout.write(
      JSON.stringify(
        {
          endpoint: cli.endpoint,
          runbookId: cli.runbookId,
          correlationId: cli.correlationId,
          result,
        },
        null,
        2
      ) + '\n'
    );
  } finally {
    await transport.close();
  }
}

main().catch((error: unknown) => {
  process.stderr.write(
    `[invokeRunbook] ${error instanceof Error ? error.message : String(error)}\n`
  );
  process.exit(1);
});
