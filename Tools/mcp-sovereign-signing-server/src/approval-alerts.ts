import { z } from 'zod';

export interface ApprovalErrorAlert {
  correlationId: string;
  errorCode: string;
  message: string;
  tool?: string;
}

const textLimit = 900;

function bounded(value: string): string {
  return value.length > textLimit ? `${value.slice(0, textLimit - 1)}…` : value;
}

export function approvalErrorAlertPayload(alert: ApprovalErrorAlert): { text: string } {
  const lines = [
    'KoreNet signing service error',
    `correlationId: ${alert.correlationId}`,
    `errorCode: ${alert.errorCode}`,
  ];
  if (alert.tool) lines.push(`tool: ${alert.tool}`);
  lines.push(`message: ${alert.message}`);
  return { text: bounded(lines.join('\n')) };
}

export async function postApprovalErrorAlert(
  webhookUrl: string,
  alert: ApprovalErrorAlert,
  fetchImpl: typeof fetch = fetch,
): Promise<void> {
  const url = new URL(z.string().min(1).parse(webhookUrl));
  if (url.protocol !== 'https:' || url.username || url.password) throw new Error('Invalid Teams webhook URL');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5_000);
  try {
    const response = await fetchImpl(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(approvalErrorAlertPayload(alert)),
      signal: controller.signal,
    });
    if (!response.ok) throw new Error(`Teams alert delivery failed with HTTP ${response.status}`);
  } finally {
    clearTimeout(timeout);
  }
}
