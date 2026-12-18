import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { access, readFile, stat } from 'node:fs/promises';
import { constants } from 'node:fs';
import { createPrivateKey, X509Certificate } from 'node:crypto';
import { Agent, fetch as secureFetch } from 'undici';
import { z } from 'zod';
import { argoRequestSchema, argoRunbookId, prepareArgoChange } from './argoOperations';
import { promotionParametersSchema, promotionRunbookId } from './operationsRuntime';

export const approvalSchema = z.object({
  version: z.literal(1), algorithm: z.literal('RS256'), authorityId: z.string().min(1), authorityRole: z.string().min(1),
  sourceChannel: z.string().min(1), runbookId: z.string().min(1), correlationId: z.string().uuid(),
  parametersSha256: z.string().regex(/^[a-f0-9]{64}$/), nonce: z.string().regex(/^[A-Za-z0-9_-]{16,128}$/),
  issuedAt: z.string().datetime(), expiresAt: z.string().datetime(), signature: z.string().min(1),
}).strict();
export const executionSchema = z.object({
  runbookId: z.enum([argoRunbookId, promotionRunbookId]), parameters: z.record(z.unknown()),
  confirmationPhrase: z.string(), correlationId: z.string().uuid(), approvalEnvelope: approvalSchema,
}).strict();
type Execution = z.infer<typeof executionSchema>;
const maxReleaseWaitMilliseconds = (2 * 1800 + 120) * 1000;
const cleanupPhaseTimeoutMilliseconds = 30000;
const cleanupTotalTimeoutMilliseconds = 3 * cleanupPhaseTimeoutMilliseconds;
async function boundedCleanup(cleanup: () => Promise<void>, timeout = cleanupPhaseTimeoutMilliseconds): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    await Promise.race([
      Promise.resolve().then(cleanup),
      new Promise<never>((_resolve, reject) => { timer = setTimeout(() => reject(new Error('Executor cleanup timed out')), timeout); }),
    ]);
  } finally { clearTimeout(timer); }
}
async function cleanupExecutor(client: Client, transport: StreamableHTTPClientTransport, agent: Agent): Promise<void> {
  try { await boundedCleanup(() => transport.terminateSession()); }
  finally {
    try { await boundedCleanup(() => client.close()); }
    finally { await boundedCleanup(() => agent.destroy()); }
  }
}
export function executorRequestTimeout(name: string, args: Record<string, unknown>): number {
  if (name !== 'runbooks_execute') return 30000;
  if (args.runbookId !== promotionRunbookId) return 840000;
  const parameters = promotionParametersSchema.parse(args.parameters);
  return (2 * parameters.timeoutSeconds + 120) * 1000;
}
const credentialSettings = ['BOB_EXECUTOR_CLIENT_CERT_FILE', 'BOB_EXECUTOR_CLIENT_KEY_FILE', 'BOB_EXECUTOR_CA_FILE', 'BOB_EXECUTOR_TOKEN_FILE'] as const;
export type ExecutorConnection = {
  call: (name: string, args: Record<string, unknown>) => Promise<unknown>;
  close: () => Promise<void>;
};

async function readRequired(setting: typeof credentialSettings[number]): Promise<Buffer> {
  const filename = process.env[setting];
  if (!filename?.trim()) throw new Error(`Required executor credential file setting missing: ${setting}`);
  try {
    await access(filename, constants.R_OK);
    const info = await stat(filename);
    if (!info.isFile() || info.size === 0) throw new Error('Unusable credential file');
    const content = await readFile(filename);
    const text = content.toString('utf8').trim();
    if (!text || (setting === 'BOB_EXECUTOR_TOKEN_FILE' && !/^[A-Za-z0-9._~+/-]+=*$/.test(text))) {
      throw new Error('Invalid credential file content');
    }
    return content;
  } catch { throw new Error(`Unusable executor credential file setting: ${setting}`); }
}

function validateClientKeyPair(cert: Buffer, key: Buffer): void {
  try {
    if (!new X509Certificate(cert).checkPrivateKey(createPrivateKey(key))) throw new Error('Key mismatch');
  } catch { throw new Error('Executor client certificate/key parsing or matching failed'); }
}

async function connectExecutor(): Promise<ExecutorConnection> {
  const [cert, key, ca, token] = await Promise.all([
    readRequired('BOB_EXECUTOR_CLIENT_CERT_FILE'), readRequired('BOB_EXECUTOR_CLIENT_KEY_FILE'),
    readRequired('BOB_EXECUTOR_CA_FILE'), readRequired('BOB_EXECUTOR_TOKEN_FILE'),
  ]);
  validateClientKeyPair(cert, key);
  const agent = new Agent({ connect: { cert, key, ca, minVersion: 'TLSv1.3', rejectUnauthorized: true }, headersTimeout: maxReleaseWaitMilliseconds, bodyTimeout: maxReleaseWaitMilliseconds });
  const fetcher: typeof fetch = (input, init) => secureFetch(input as Parameters<typeof secureFetch>[0], {
    ...init as Parameters<typeof secureFetch>[1], dispatcher: agent, redirect: 'error',
    signal: init?.method === 'DELETE' ? AbortSignal.timeout(cleanupPhaseTimeoutMilliseconds) : init?.signal,
  }) as unknown as Promise<Response>;
  const client = new Client({ name: 'mcp-bob-executor-client', version: '1.0.0' });
  const transport = new StreamableHTTPClientTransport(new URL('https://mcp-runbook-executor.korenet.cloud/mcp'), {
    fetch: fetcher, requestInit: { headers: { Authorization: `Bearer ${token.toString('utf8').trim()}` } },
  });
  try { await client.connect(transport, { timeout: 30000 }); }
  catch {
    const failure = new Error('Authenticated executor connection failed');
    try { await boundedCleanup(() => cleanupExecutor(client, transport, agent), cleanupTotalTimeoutMilliseconds); }
    catch { throw failure; }
    throw failure;
  }
  return {
    call: (name, args) => client.callTool({ name, arguments: args }, undefined, { timeout: executorRequestTimeout(name, args) }),
    close: () => cleanupExecutor(client, transport, agent),
  };
}

export function validateExecution(input: unknown): Execution {
  const request = executionSchema.parse(input);
  const envelope = request.approvalEnvelope;
  if (envelope.runbookId !== request.runbookId || envelope.correlationId !== request.correlationId ||
      request.confirmationPhrase !== `CONFIRM RUNBOOK EXECUTION: ${request.runbookId}`) throw new Error('Approval context or confirmation mismatch');
  if (Date.parse(envelope.expiresAt) <= Date.now() || Date.parse(envelope.issuedAt) > Date.now() + 30000) throw new Error('Approval is expired or not yet valid');
  if (request.runbookId === argoRunbookId) {
    const { execute, executionIntentObject, ...change } = request.parameters;
    z.boolean().parse(execute);
    argoRequestSchema.parse(change);
    const expected = prepareArgoChange(change, request.correlationId).parameters.executionIntentObject;
    z.object({ runbookId: z.literal(expected.runbookId), requestedAction: z.literal(expected.requestedAction),
      movesMoney: z.literal(false), financialExecution: z.literal(false), verificationOnly: z.literal(false) }).strict().parse(executionIntentObject);
  } else {
    promotionParametersSchema.parse(request.parameters);
  }
  return request;
}

function parseRegistry(response: unknown) {
  const registry = z.object({ content: z.array(z.object({ type: z.string(), text: z.string().optional() })), isError: z.boolean().optional() }).parse(response);
  if (registry.isError) throw new Error('Executor registry unavailable');
  return registry.content.filter(item => item.type === 'text' && item.text).flatMap(item => {
    const data = z.object({ runbooks: z.array(z.object({ runbookId: z.string().optional(), executable: z.boolean().optional(), disabledForExecution: z.boolean().optional() }).passthrough()) }).parse(JSON.parse(item.text!));
    return data.runbooks;
  });
}

export async function executeOperations(input: unknown, connect: () => Promise<ExecutorConnection> = connectExecutor) {
  const request = validateExecution(input);
  const connection = await connect();
  let submitted = false;
  let outcome: unknown;
  try {
    const entries = parseRegistry(await connection.call('runbooks_listRegistered', {}));
    const matches = entries.filter(item => item.runbookId === request.runbookId);
    if (!matches.length || matches.some(item => item.executable !== true || item.disabledForExecution === true)) throw new Error('Requested runbook is not enabled and executable in the live registry');
    submitted = true;
    outcome = await connection.call('runbooks_execute', { ...request, severity: 'HIGH' });
  } catch {
    outcome = { status: submitted ? 'UNKNOWN' : 'BLOCKED', correlationId: request.correlationId, runbookId: request.runbookId,
      automaticRetry: false, message: submitted ? 'Executor response unavailable. Inspect authority provenance and live state before any further execution.' : 'Execution was not sent. Check authenticated executor connectivity and registration.' };
  } finally {
    try { await boundedCleanup(() => connection.close(), cleanupTotalTimeoutMilliseconds); }
    catch { outcome = { ...(typeof outcome === 'object' && outcome !== null ? outcome : {}),
      result: outcome, transportCleanupFailed: true, correlationId: request.correlationId, automaticRetry: false }; }
  }
  return outcome;
}

export async function operationsReadiness(connect: () => Promise<ExecutorConnection> = connectExecutor) {
  const missing: string[] = [];
  const unsetCredentialFileSettings: string[] = [];
  const unusableCredentialFileSettings: string[] = [];
  const credentials = new Map<typeof credentialSettings[number], Buffer>();
  for (const setting of credentialSettings) {
    const filename = process.env[setting];
    if (!filename?.trim()) { missing.push(setting); unsetCredentialFileSettings.push(setting); continue; }
    try {
      credentials.set(setting, await readRequired(setting));
    } catch { missing.push(setting); unusableCredentialFileSettings.push(setting); }
  }
  if (missing.length) return { ready: false, missingCredentialFileSettings: missing,
    unsetCredentialFileSettings, unusableCredentialFileSettings, executionAttempted: false };
  try {
    validateClientKeyPair(credentials.get('BOB_EXECUTOR_CLIENT_CERT_FILE')!, credentials.get('BOB_EXECUTOR_CLIENT_KEY_FILE')!);
  } catch {
    return { ready: false, reason: 'Executor client certificate/key parsing or matching failed', executionAttempted: false };
  }
  let connection: ExecutorConnection | undefined;
  let result: {
    ready: boolean; executionAttempted: false; reason?: string;
    runbooks?: { runbookId: string; executable: boolean }[];
    pnrPreflightVerified?: false; signedApprovalStillRequired?: true; transportCleanupFailed?: boolean;
    result?: unknown;
  } = { ready: false, executionAttempted: false };
  try {
    connection = await connect();
    const entries = parseRegistry(await connection.call('runbooks_listRegistered', {}));
    const runbooks = [argoRunbookId, promotionRunbookId].map(runbookId => {
      const matches = entries.filter(item => item.runbookId === runbookId);
      return { runbookId, executable: matches.length > 0 && matches.every(item => item.executable === true && item.disabledForExecution !== true) };
    });
    result = { ready: runbooks.every(item => item.executable), runbooks, executionAttempted: false, pnrPreflightVerified: false, signedApprovalStillRequired: true };
  } catch {
    result = { ready: false, reason: 'Authenticated executor registry query failed', executionAttempted: false };
  } finally {
    if (connection) {
      const connected = connection;
      try { await boundedCleanup(() => connected.close(), cleanupTotalTimeoutMilliseconds); }
      catch {
        result = { ...result, result, ready: false, transportCleanupFailed: true,
          reason: 'Executor connection cleanup failed', executionAttempted: false };
      }
    }
  }
  return result;
}