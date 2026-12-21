export interface ThreadReference {
  teamId: string;
  channelId: string;
  messageId: string;
}

export async function postBotThreadReply(
  reference: ThreadReference,
  text: string,
  correlationId: string,
  options: { proxyUrl: string; botAppId: string | undefined; timeoutMs: number },
  send: typeof fetch = fetch,
): Promise<void> {
  if (!options.botAppId || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(options.botAppId)) throw new Error('REPLY_BOT_APP_ID must identify the replying bot');
  if (!/^19:[A-Za-z0-9._@:-]+$/.test(reference.channelId) || !/^\d+$/.test(reference.messageId)) throw new Error('Invalid Teams channel thread reference');
  if (!text.trim() || !correlationId) throw new Error('Reply and correlationId are required');
  const base = new URL(options.proxyUrl);
  if (!['http:', 'https:'].includes(base.protocol) || base.username || base.password || base.search || base.hash) throw new Error('Invalid bot proxy URL');
  const response = await send(new URL('/api/proactive', base), {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-correlation-id': correlationId },
    body: JSON.stringify({
      conversationId: `${reference.channelId};messageid=${reference.messageId}`,
      botAppId: options.botAppId,
      message: text,
      title: 'KoreNet',
    }),
    signal: AbortSignal.timeout(options.timeoutMs),
  });
  if (!response.ok) {
    const error = new Error(`Bot thread reply HTTP ${response.status}`);
    Object.assign(error, { statusCode: response.status });
    throw error;
  }
  const result = await response.json() as { sent?: boolean; conversationId?: string };
  if (result.sent !== true || result.conversationId !== `${reference.channelId};messageid=${reference.messageId}`) {
    throw new Error('Bot thread reply was not confirmed for the requested conversation');
  }
}