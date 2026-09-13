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

export function requiresTeamsAlert(severity: AlertSeverity, event: string): boolean {
  return severity === 'HIGH' || severity === 'CRITICAL' || /(FAILED|REJECTED|ERROR)/i.test(event);
}

export async function postTeamsAlert(
  webhookUrl: string,
  context: TeamsAlertContext,
  fetchImpl: FetchLike = fetch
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

  const lines = [
    `KoreNet ${context.severity} runbook alert`,
    `Event: ${context.event}`,
    `CorrelationId: ${context.correlationId}`,
    `Topic: ${context.topic}`,
  ];
  if (context.runbookId) lines.push(`Runbook: ${context.runbookId}`);
  if (context.status) lines.push(`Status: ${context.status}`);

  let response: Response;
  try {
    response = await fetchImpl(webhookUrl, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ text: lines.join('\n') }),
    });
  } catch {
    throw new Error(`Teams webhook transport failed; destinationHost=${destinationHost}; correlationId=${context.correlationId}; delivery outcome unknown`);
  }
  if (!response.ok) {
    throw new Error(`Teams webhook returned HTTP ${response.status}; destinationHost=${destinationHost}; correlationId=${context.correlationId}`);
  }
}