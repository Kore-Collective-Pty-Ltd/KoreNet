import { approvalErrorAlertPayload, postApprovalErrorAlert } from './approval-alerts';

const alert = {
  correlationId: '33333333-3333-4333-8333-333333333333',
  errorCode: 'APPROVAL_TEST',
  message: 'safe diagnostic',
  tool: 'sign_runbookApproval',
};

test('builds a bounded secret-free Teams payload', () => {
  const payload = approvalErrorAlertPayload({ ...alert, message: `x${'a'.repeat(2000)}` });
  expect(payload.text.length).toBeLessThanOrEqual(950);
  expect(payload.text).toContain(alert.correlationId);
  expect(payload.text).toContain('APPROVAL_TEST');
  expect(payload.text).not.toContain('webhook');
});

test('posts JSON to an HTTPS webhook and fails on non-2xx delivery', async () => {
  const fetchImpl = jest.fn(async () => new Response(null, { status: 200 })) as unknown as typeof fetch;
  await postApprovalErrorAlert('https://example.invalid/webhook', alert, fetchImpl);
  expect(fetchImpl).toHaveBeenCalledWith(expect.any(URL), expect.objectContaining({ method: 'POST' }));
  const body = JSON.parse(String((fetchImpl as jest.Mock).mock.calls[0][1].body));
  expect(body.text).toContain('safe diagnostic');

  const failing = jest.fn(async () => new Response(null, { status: 500 })) as unknown as typeof fetch;
  await expect(postApprovalErrorAlert('https://example.invalid/webhook', alert, failing)).rejects.toThrow('HTTP 500');
});

test('rejects non-HTTPS or credentialed webhook URLs', async () => {
  const fetchImpl = jest.fn(async () => new Response(null, { status: 200 })) as unknown as typeof fetch;
  await expect(postApprovalErrorAlert('http://example.invalid/webhook', alert, fetchImpl)).rejects.toThrow('Invalid Teams webhook URL');
  await expect(postApprovalErrorAlert('https://user:secret@example.invalid/webhook', alert, fetchImpl)).rejects.toThrow('Invalid Teams webhook URL');
  expect(fetchImpl).not.toHaveBeenCalled();
});
