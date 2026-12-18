import { createRunbookFailureResult, serializeRunbookErrorChain } from './runbookFailureResult';

describe('runbook failure result', () => {
  it('returns the actual error and inner error as an MCP error result', () => {
    const innerError = Object.assign(new Error('SM-DP+ rejected activation code'), {
      code: 'ESIM_ACTIVATION_REJECTED',
      statusCode: 502,
    });
    const error = new Error('Agent eSIM provisioning failed', { cause: innerError });

    const result = createRunbookFailureResult('RB-ESIM-FLEET-PROVISION-001', 'corr-1', 'HIGH', error);
    const payload = JSON.parse(result.content[0].text);

    expect(result.isError).toBe(true);
    expect(payload.status).toBe('FAILED');
    expect(payload.message).toBe('Agent eSIM provisioning failed');
    expect(payload.error).toEqual({ name: 'Error', message: 'Agent eSIM provisioning failed' });
    expect(payload.innerError).toEqual({
      name: 'Error',
      message: 'SM-DP+ rejected activation code',
      code: 'ESIM_ACTIVATION_REJECTED',
      statusCode: 502,
    });
    expect(payload.innerExceptionChain).toEqual([payload.innerError]);
    expect(JSON.stringify(payload)).not.toMatch(/cancelled|canceled/i);
  });

  it('terminates a circular cause chain safely', () => {
    const error = new Error('circular failure') as Error & { cause?: unknown };
    error.cause = error;

    expect(serializeRunbookErrorChain(error)).toEqual([
      { name: 'Error', message: 'circular failure' },
    ]);
  });

  it('unwraps AggregateError.errors[] (e.g. Promise.allSettled audit-delivery failures)', () => {
    const serviceBusFailure = Object.assign(new Error('getaddrinfo ENOTFOUND korenet-servicebus-premium.servicebus.windows.net'), {
      code: 'ENOTFOUND',
    });
    const teamsFailure = Object.assign(new Error('Teams webhook responded 401'), {
      statusCode: 401,
    });
    const error = new AggregateError([serviceBusFailure, teamsFailure], 'Audit event delivery failed');

    const chain = serializeRunbookErrorChain(error);

    expect(chain[0]).toEqual({ name: 'AggregateError', message: 'Audit event delivery failed' });
    expect(chain[1]).toEqual({
      name: 'Error',
      message: 'getaddrinfo ENOTFOUND korenet-servicebus-premium.servicebus.windows.net',
      code: 'ENOTFOUND',
    });
    expect(chain[2]).toEqual({
      name: 'Error',
      message: 'Teams webhook responded 401',
      statusCode: 401,
    });
  });
});