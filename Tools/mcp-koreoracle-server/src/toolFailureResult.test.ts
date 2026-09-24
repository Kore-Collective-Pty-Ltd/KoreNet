import { createToolFailureResult, serializeToolErrorChain } from './toolFailureResult.js';

test('preserves structured nested error evidence with correlation context', () => {
  const inner = Object.assign(new Error('upstream refused'), { code: 'ECONNREFUSED', status: 503 });
  const outer = new Error('price feed failed', { cause: inner });

  const result = createToolFailureResult(
    'koreoracle.getPriceFeed',
    '11111111-1111-4111-8111-111111111111',
    { symbol: 'BTC' },
    outer,
  );
  const payload = JSON.parse(result.content[0].text);

  expect(result.isError).toBe(true);
  expect(payload).toMatchObject({
    success: false,
    status: 'ERROR',
    operation: 'koreoracle.getPriceFeed',
    correlationId: '11111111-1111-4111-8111-111111111111',
    symbol: 'BTC',
    message: 'price feed failed',
    innerError: {
      message: 'upstream refused',
      code: 'ECONNREFUSED',
      status: 503,
    },
  });
});

test('bounds cyclic error causes without suppressing the primary failure', () => {
  const error = new Error('cyclic failure') as Error & { cause?: unknown };
  error.cause = error;

  const chain = serializeToolErrorChain(error);

  expect(chain).toEqual([{ name: 'Error', message: 'cyclic failure' }]);
});