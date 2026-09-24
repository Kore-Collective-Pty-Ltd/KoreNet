import {
  createToolFailureResult,
  serializeToolErrorChain,
} from './toolFailureResult';

describe('serializeToolErrorChain', () => {
  it('serializes a single Error with name + message', () => {
    const chain = serializeToolErrorChain(new Error('boom'));
    expect(chain).toHaveLength(1);
    expect(chain[0]).toMatchObject({ name: 'Error', message: 'boom' });
  });

  it('walks the cause chain in order', () => {
    const root = new Error('root cause');
    const mid = new Error('mid') as Error & { cause?: unknown };
    mid.cause = root;
    const top = new Error('top') as Error & { cause?: unknown };
    top.cause = mid;
    const chain = serializeToolErrorChain(top);
    expect(chain.map((e) => e.message)).toEqual(['top', 'mid', 'root cause']);
  });

  it('captures status/code/statusCode fields when present', () => {
    const err = new Error('upstream 503') as Error & {
      status?: number;
      code?: string;
      statusCode?: number;
    };
    err.status = 503;
    err.code = 'EUPSTREAM';
    err.statusCode = 503;
    const [first] = serializeToolErrorChain(err);
    expect(first).toMatchObject({ status: 503, code: 'EUPSTREAM', statusCode: 503 });
  });

  it('handles non-Error values', () => {
    const chain = serializeToolErrorChain('plain string failure');
    expect(chain).toEqual([{ name: 'string', message: 'plain string failure' }]);
  });

  it('is cycle-safe (does not infinite-loop on self-referencing cause)', () => {
    const a = new Error('a') as Error & { cause?: unknown };
    a.cause = a;
    const chain = serializeToolErrorChain(a);
    expect(chain.length).toBeGreaterThanOrEqual(1);
    expect(chain.length).toBeLessThanOrEqual(12);
  });
});

describe('createToolFailureResult', () => {
  it('produces a fail-closed MCP tool result with correlationId + context', () => {
    const result = createToolFailureResult(
      'life_getLedgerBalance',
      'corr-123',
      { account: 'KID-ACC-LEDGER-x' },
      new Error('upstream 404')
    );
    expect(result.isError).toBe(true);
    const payload = JSON.parse(result.content[0].text);
    expect(payload).toMatchObject({
      success: false,
      status: 'ERROR',
      operation: 'life_getLedgerBalance',
      correlationId: 'corr-123',
      account: 'KID-ACC-LEDGER-x',
      message: 'upstream 404',
    });
  });

  it('exposes the inner exception chain for multi-cause errors', () => {
    const root = new Error('connection refused');
    const wrap = new Error('proxy failed') as Error & { cause?: unknown };
    wrap.cause = root;
    const result = createToolFailureResult('life_getHealth', 'c1', {}, wrap);
    const payload = JSON.parse(result.content[0].text);
    expect(payload.message).toBe('proxy failed');
    expect(payload.innerError).toMatchObject({ message: 'connection refused' });
    expect(payload.innerExceptionChain).toHaveLength(1);
  });

  it('never throws on an undefined error', () => {
    const result = createToolFailureResult('life_getHealth', 'c1', {}, undefined);
    expect(result.isError).toBe(true);
    const payload = JSON.parse(result.content[0].text);
    expect(payload.success).toBe(false);
  });
});
