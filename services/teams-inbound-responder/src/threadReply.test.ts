import { postBotThreadReply } from './threadReply';

const reference = { teamId: 'team', channelId: '19:channel@thread.tacv2', messageId: '123456' };
const options = { proxyUrl: 'http://bot.internal:8080', botAppId: '7178fbe6-a8a9-4637-b28b-89f55ee03307', timeoutMs: 1000 };
const conversationId = `${reference.channelId};messageid=${reference.messageId}`;

test('uses stored-reference bot endpoint and preserves thread and correlation', async () => {
  const send = jest.fn().mockResolvedValue({ ok: true, json: async () => ({ sent: true, conversationId }) });
  await postBotThreadReply(reference, 'Reply', 'correlation', options, send);
  expect(send.mock.calls[0][0].toString()).toBe('http://bot.internal:8080/api/proactive');
  expect(JSON.parse(send.mock.calls[0][1].body)).toEqual({ conversationId, botAppId: options.botAppId, message: 'Reply', title: 'KoreNet' });
  expect(send.mock.calls[0][1].headers['x-correlation-id']).toBe('correlation');
});
test('missing stored reference is a failure, not a fallback Graph post', async () => {
  const send = jest.fn().mockResolvedValue({ ok: false, status: 404 });
  await expect(postBotThreadReply(reference, 'Reply', 'correlation', options, send)).rejects.toMatchObject({ statusCode: 404 });
  expect(send).toHaveBeenCalledTimes(1);
});
test.each([{ sent: false, conversationId }, { sent: true, conversationId: 'another-thread' }])('rejects unconfirmed or mismatched response', async (body) => {
  const send = jest.fn().mockResolvedValue({ ok: true, json: async () => body });
  await expect(postBotThreadReply(reference, 'Reply', 'correlation', options, send)).rejects.toThrow('not confirmed');
});
test('missing identity rejects before any network call', async () => {
  const send = jest.fn();
  await expect(postBotThreadReply(reference, 'Reply', 'correlation', { ...options, botAppId: undefined }, send)).rejects.toThrow('REPLY_BOT_APP_ID');
  expect(send).not.toHaveBeenCalled();
});