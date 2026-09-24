import { describe, expect, it } from '@jest/globals';
import {
  createToolFailureResult,
  serializeToolFailure,
} from './toolFailureResult';

describe('PostgreSQL MCP structured failures', () => {
  it('returns the exception and inner exception instead of cancellation text', () => {
    const inner = Object.assign(new Error('relation does not exist'), {
      code: '42P01',
    });
    const outer = new Error('PostgreSQL query failed', { cause: inner });

    const failure = serializeToolFailure(outer);

    expect(failure.error).toEqual({
      name: 'Error',
      message: 'PostgreSQL query failed',
    });
    expect(failure.innerError).toEqual({
      name: 'Error',
      message: 'relation does not exist',
      code: '42P01',
    });
    expect(failure.innerExceptionChain).toEqual([failure.innerError]);
    expect(JSON.stringify(failure)).not.toMatch(/user cancel|cancelled|canceled/i);
  });

  it('preserves the same contract in an MCP tool failure result', () => {
    const result = createToolFailureResult(
      'postgres.query',
      '97acae63-a3e5-4f25-a084-21d579b01929',
      { maxRows: 100 },
      new Error('connection timed out'),
    );
    const payload = JSON.parse(result.content[0].text);

    expect(result.isError).toBe(true);
    expect(payload).toMatchObject({
      success: false,
      status: 'ERROR',
      operation: 'postgres.query',
      message: 'connection timed out',
      error: { name: 'Error', message: 'connection timed out' },
      innerError: null,
      innerExceptionChain: [],
    });
  });
});