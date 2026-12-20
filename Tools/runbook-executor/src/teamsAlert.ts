export type AlertSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export interface TeamsAlertContext {
  correlationId: string;
  severity: AlertSeverity;
  topic: string;
  event: string;
  runbookId?: string;
  status?: string;
}

type FetchLike = typeof fetch;

export interface TeamsAlertOptions {
  attempts?: number;
  timeoutMs?: number;
  retryDelayMs?: number;
}

const DEFAULT_ATTEMPTS = 3;
const DEFAULT_TIMEOUT_MS = 15_000;
const DEFAULT_RETRY_DELAY_MS = 1_000;

export function requiresTeamsAlert(severity: AlertSeverity, event: string): boolean {
  return severity === 'HIGH' || severity === 'CRITICAL' || /(FAILED|REJECTED|ERROR)/i.test(event);
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function postTeamsAlertOnce(
  webhookUrl: string,
  destinationHost: string,
  context: TeamsAlertContext,
  fetchImpl: FetchLike,
  timeoutMs: number
): Promise<void> {
  const lines = [
    `KoreNet ${context.severity} runbook alert`,
    `Event: ${context.event}`,
    `CorrelationId: ${context.correlationId}`,
    `Topic: ${context.topic}`,
  ];
  if (context.runbookId) lines.push(`Runbook: ${context.runbookId}`);
  if (context.status) lines.push(`Status: ${context.status}`);

  let response: Response;
  const controller = new AbortController();
  let deadline: ReturnType<typeof setTimeout> | undefined;
  try {
    const timeout = new Promise<Response>((_resolve, reject) => {
      deadline = setTimeout(() => {
        controller.abort();
        reject(new Error('Teams delivery deadline exceeded'));
      }, timeoutMs);
    });
    response = await Promise.race([
      fetchImpl(webhookUrl, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ text: lines.join('\n') }),
        signal: controller.signal,
      }),
      timeout,
    ]);
  } catch {
    throw new Error(`Teams webhook transport failed; destinationHost=${destinationHost}; correlationId=${context.correlationId}; delivery outcome unknown`);
  } finally {
    if (deadline !== undefined) clearTimeout(deadline);
  }
  if (!response.ok) {
    throw new Error(`Teams webhook returned HTTP ${response.status}; destinationHost=${destinationHost}; correlationId=${context.correlationId}`);
  }
}

export async function postTeamsAlert(
  webhookUrl: string,
  context: TeamsAlertContext,
  fetchImpl: FetchLike = fetch,
  options: TeamsAlertOptions = {}
): Promise<void> {
  if (!webhookUrl.trim()) {
    throw new Error('TEAMS_WEBHOOK_URL is required for HIGH/CRITICAL audit events');
  }

  let destinationHost: string;
  try {
    destinationHost = new URL(webhookUrl).hostname;
  } catch {
    throw new Error('TEAMS_WEBHOOK_URL is malformed; URL redacted');
  }

  const attempts = Math.max(1, options.attempts ?? DEFAULT_ATTEMPTS);
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const retryDelayMs = options.retryDelayMs ?? DEFAULT_RETRY_DELAY_MS;

  let lastError: unknown;
  for (let attempt = 1; attempt <= attempts; attempt += 1) {
    try {
      await postTeamsAlertOnce(webhookUrl, destinationHost, context, fetchImpl, timeoutMs);
      return;
    } catch (error) {
      lastError = error;
      const retryable = !(error instanceof Error && /HTTP 4(?!29|08|09)/.test(error.message));
      if (!retryable || attempt === attempts) break;
      await delay(retryDelayMs * attempt);
    }
  }
  throw lastError;
}
