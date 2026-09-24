import { createToolFailureResult } from './toolFailureResult.js';

describe('createToolFailureResult', () => {
  it('returns the actual Service Bus error and inner error without cancellation text', () => {
    const inner = Object.assign(new Error('Subscription does not exist'), {
      code: 'MessagingEntityNotFound',
      statusCode: 404,
    });
    const error = new Error('Peek failed', { cause: inner });

    const result = createToolFailureResult(
      'eventbus.peek',
      'corr-1',
      { topic: 'korenet-infrastructure-errors', subscriptionName: 'logicapp-alert-router' },
      error,
    );
    const payload = JSON.parse(result.content[0].text);

    expect(result.isError).toBe(true);
    expect(payload.error).toEqual({ name: 'Error', message: 'Peek failed' });
    expect(payload.innerError).toEqual({
      name: 'Error',
      message: 'Subscription does not exist',
      code: 'MessagingEntityNotFound',
      statusCode: 404,
    });
    expect(JSON.stringify(payload)).not.toMatch(/cancelled|canceled/i);
  });
});