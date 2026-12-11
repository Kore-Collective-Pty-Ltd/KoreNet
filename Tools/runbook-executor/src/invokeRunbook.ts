import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import fs from 'node:fs';
import type { ApprovalEnvelope } from './approvalEnvelope';

type CliArgs = {
  endpoint: string;
  fallbackEndpoint?: string;
  runbookId: string;
  confirmationPhrase: string;
  correlationId: string;
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  parameters: Record<string, unknown>;
  approvalEnvelope: ApprovalEnvelope;
  checkerApprovalEnvelope?: ApprovalEnvelope;
};

type InvokeSuccess = {
  endpoint: string;
  runbookId: string;
  correlationId: string;
  result: unknown;
};

type ErrorWithDetails = Error & {
  cause?: unknown;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
  response?: unknown;
  body?: unknown;
};

type McpTextContent = { type?: unknown; text?: unknown };
type McpToolResult = { isError?: unknown; content?: unknown };

class RunbookToolError extends Error {
  code = 'RUNBOOK_TOOL_ERROR';
  body: unknown;

  constructor(message: string, body: unknown) {
    super(message, { cause: body });
    this.name = 'RunbookToolError';
    this.body = body;
  }
}

const DEFAULT_PRODUCTION_ENDPOINT = 'https://mcp-runbook-executor.korenet.cloud/mcp';
const DEFAULT_LOCAL_ENDPOINT = 'http://localhost:9094/mcp';

function isTransientSessionError(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error);
  return /Session not found|streamable http error/i.test(message);
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export function safeJson(value: unknown): string | undefined {
  if (value === undefined) return undefined;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export function errorDetail(error: unknown): Record<string, unknown> {
  if (!(error instanceof Error)) {
    const serialized = safeJson(error) ?? String(error);
    const message =
      error && typeof error === 'object' && 'message' in error &&
      typeof (error as { message?: unknown }).message === 'string'
        ? (error as { message: string }).message
        : serialized;
    return { name: error === null ? 'null' : typeof error, message, body: serialized.slice(0, 3000) };
  }

  const detailed = error as ErrorWithDetails;
  const detail: Record<string, unknown> = { name: error.name, message: error.message };
  if (detailed.code !== undefined) detail['code'] = detailed.code;
  if (detailed.status !== undefined) detail['status'] = detailed.status;
  if (detailed.statusCode !== undefined) detail['statusCode'] = detailed.statusCode;
  const response = safeJson(detailed.response);
  if (response !== undefined) detail['response'] = response.slice(0, 3000);
  const body = safeJson(detailed.body);
  if (body !== undefined) detail['body'] = body.slice(0, 3000);
  return detail;
}

export function buildErrorChain(error: unknown): Record<string, unknown>[] {
  const chain: Record<string, unknown>[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;
  for (let depth = 0; depth < 12; depth += 1) {
    if (current === undefined || current === null || seen.has(current)) break;
    seen.add(current);
    chain.push(errorDetail(current));
    current = current instanceof Error ? (current as ErrorWithDetails).cause : undefined;
  }
  return chain;
}

export function formatErrorReport(error: unknown): string {
  const chain = buildErrorChain(error);
  return JSON.stringify({
    status: 'ERROR',
    error: chain[0] ?? { message: errorMessage(error) },
    innerExceptionChain: chain.slice(1),
  }, null, 2);
}

function parseJsonIfPossible(raw: string): unknown {
  try {
    return JSON.parse(raw) as unknown;
  } catch {
    return raw;
  }
}

function firstTextContent(result: McpToolResult): string | undefined {
  const content = Array.isArray(result.content) ? result.content : [];
  for (const entry of content) {
    const candidate = entry as McpTextContent;
    if (candidate?.type === 'text' && typeof candidate.text === 'string') return candidate.text;
  }
  return undefined;
}

export function throwIfRunbookToolError(result: unknown): void {
  const toolResult = result as McpToolResult;
  if (toolResult?.isError !== true) return;
  const rawText = firstTextContent(toolResult);
  const body = rawText ? parseJsonIfPossible(rawText) : result;
  const message =
    body && typeof body === 'object' && 'message' in body &&
    typeof (body as { message?: unknown }).message === 'string'
      ? (body as { message: string }).message
      : rawText || 'runbooks_execute returned an MCP error result';
  throw new RunbookToolError(message, body);
}

export function loadApprovalEnvelopeFile(filePath: string): ApprovalEnvelope {
  const parsed: unknown = JSON.parse(fs.readFileSync(filePath, 'utf8'));
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new Error('approval envelope file must contain a JSON object');
  }
  const envelope = parsed as Partial<ApprovalEnvelope>;
  if (
    envelope.version !== 1 || envelope.algorithm !== 'RS256' ||
    typeof envelope.runbookId !== 'string' || typeof envelope.correlationId !== 'string' ||
    typeof envelope.signature !== 'string' || envelope.signature.length === 0
  ) {
    throw new Error('approval envelope file is missing required signed-envelope fields');
  }
  return envelope as ApprovalEnvelope;
}

function parseArgs(argv: string[]): CliArgs {
  const args = new Map<string, string>();
  const positionals: string[] = [];
  for (let index = 0; index < argv.length; index += 1) {
    const token = argv[index];
    if (!token.startsWith('--')) {
      positionals.push(token);
      continue;
    }
    const key = token.slice(2);
    const value = argv[index + 1];
    if (!value || value.startsWith('--')) throw new Error(`Missing value for --${key}`);
    args.set(key, value);
    index += 1;
  }

  const endpoint = args.get('endpoint') ?? positionals[0] ??
    process.env['RUNBOOK_MCP_PRODUCTION_ENDPOINT'] ?? process.env['RUNBOOK_MCP_ENDPOINT'] ??
    DEFAULT_PRODUCTION_ENDPOINT;
  // Localhost is NEVER an automatic production fallback. It is used only when
  // explicitly provided (--fallback-endpoint / RUNBOOK_MCP_FALLBACK_ENDPOINT) or
  // when a developer opts in via RUNBOOK_ALLOW_LOCAL_FALLBACK=true after
  // port-forwarding the executor locally. In production (no opt-in) there is no
  // localhost fallback.
  const explicitFallback = args.get('fallback-endpoint') ?? process.env['RUNBOOK_MCP_FALLBACK_ENDPOINT'];
  const allowLocalDevFallback = process.env['RUNBOOK_ALLOW_LOCAL_FALLBACK'] === 'true';
  const fallbackEndpoint = explicitFallback ?? (allowLocalDevFallback ? DEFAULT_LOCAL_ENDPOINT : undefined);
  const runbookId = args.get('runbook-id') ?? positionals[1];
  if (!runbookId) throw new Error('Missing required --runbook-id');

  const envelopeFile = args.get('approval-envelope-file');
  if (!envelopeFile) throw new Error('Missing required --approval-envelope-file');
  const approvalEnvelope = loadApprovalEnvelopeFile(envelopeFile);
  if (approvalEnvelope.runbookId !== runbookId) {
    throw new Error('approval envelope runbookId does not match --runbook-id');
  }

  const correlationId = args.get('correlation-id') ?? approvalEnvelope.correlationId;
  if (approvalEnvelope.correlationId !== correlationId) {
    throw new Error('approval envelope correlationId does not match --correlation-id');
  }

  const checkerEnvelopeFile = args.get('checker-approval-envelope-file');
  let checkerApprovalEnvelope: ApprovalEnvelope | undefined;
  if (checkerEnvelopeFile) {
    checkerApprovalEnvelope = loadApprovalEnvelopeFile(checkerEnvelopeFile);
    if (checkerApprovalEnvelope.runbookId !== runbookId) {
      throw new Error('checker approval envelope runbookId does not match --runbook-id');
    }
    if (checkerApprovalEnvelope.correlationId !== correlationId) {
      throw new Error('checker approval envelope correlationId does not match --correlation-id');
    }
    if (checkerApprovalEnvelope.authorityId === approvalEnvelope.authorityId) {
      throw new Error('checker approval envelope must be signed by a different authority than the maker envelope');
    }
  }
  const confirmationPhrase = args.get('confirmation-phrase') ?? positionals[2] ??
    `CONFIRM RUNBOOK EXECUTION: ${runbookId}`;
  const severityArg = (args.get('severity') ?? positionals[5] ?? 'HIGH').toUpperCase();
  if (!['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'].includes(severityArg)) {
    throw new Error(`Invalid --severity: ${severityArg}`);
  }

  const parametersFile = args.get('parameters-file');
  const parametersRaw = parametersFile !== undefined
    ? fs.readFileSync(parametersFile, 'utf8')
    : (args.get('parameters-json') ?? positionals[4] ?? '{}');
  const parsedParameters: unknown = JSON.parse(parametersRaw);
  if (!parsedParameters || typeof parsedParameters !== 'object' || Array.isArray(parsedParameters)) {
    throw new Error('parameters must be a JSON object');
  }

  return {
    endpoint,
    fallbackEndpoint,
    runbookId,
    confirmationPhrase,
    correlationId,
    severity: severityArg as CliArgs['severity'],
    parameters: parsedParameters as Record<string, unknown>,
    approvalEnvelope,
    checkerApprovalEnvelope,
  };
}

async function invokeRunbookOnce(cli: CliArgs, endpoint: string): Promise<InvokeSuccess> {
  const client = new Client({ name: 'runbook-invoker', version: '1.1.0' });
  const transport = new StreamableHTTPClientTransport(new URL(endpoint));
  await client.connect(transport);
  try {
    const tools = await client.listTools();
    if (!tools.tools.some((tool) => tool.name === 'runbooks_execute')) {
      throw new Error('runbooks_execute tool is not exposed by the target MCP endpoint');
    }
    const result = await client.callTool({
      name: 'runbooks_execute',
      arguments: {
        runbookId: cli.runbookId,
        parameters: cli.parameters,
        confirmationPhrase: cli.confirmationPhrase,
        correlationId: cli.correlationId,
        severity: cli.severity,
        approvalEnvelope: cli.approvalEnvelope,
        ...(cli.checkerApprovalEnvelope ? { checkerApprovalEnvelope: cli.checkerApprovalEnvelope } : {}),
      },
    });
    throwIfRunbookToolError(result);
    return { endpoint, runbookId: cli.runbookId, correlationId: cli.correlationId, result };
  } finally {
    await transport.close();
  }
}

async function main(): Promise<void> {
  const cli = parseArgs(process.argv.slice(2));
  const endpoints = [cli.endpoint, cli.fallbackEndpoint].filter(
    (value, index, values): value is string => Boolean(value) && values.indexOf(value) === index,
  );
  let lastError: unknown;
  for (let index = 0; index < endpoints.length; index += 1) {
    const endpoint = endpoints[index];
    try {
      const output = await invokeRunbookOnce(cli, endpoint);
      process.stdout.write(`${JSON.stringify(output, null, 2)}\n`);
      return;
    } catch (error: unknown) {
      lastError = error;
      if (index === 0 && isTransientSessionError(error)) {
        try {
          const output = await invokeRunbookOnce(cli, endpoint);
          process.stdout.write(`${JSON.stringify(output, null, 2)}\n`);
          return;
        } catch (retryError: unknown) {
          lastError = retryError;
        }
      }
    }
  }
  throw lastError;
}

if (require.main === module) {
  main().catch((error: unknown) => {
    process.stderr.write(`[invokeRunbook] failed.\n${formatErrorReport(error)}\n`);
    process.exit(1);
  });
}