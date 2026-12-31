import { COMPLIANCE_TOPIC, createExecutionGuard, EXECUTION_FORBIDDEN_REASON } from './executionGuard';

function deps(overrides: Partial<Parameters<typeof createExecutionGuard>[0]> = {}) {
  return {
    recordViolation: jest.fn(async () => undefined),
    routeError: jest.fn(async () => undefined),
    publishEvent: jest.fn(async () => undefined),
    ...overrides,
  };
}

describe('Economic Brain execution guard (fail-closed, SAFE REPLACEMENT PATTERN)', () => {
  it('is a no-op for shadow-mode calls', async () => {
    const d = deps();
    const guard = createExecutionGuard(d);
    await expect(guard('econ_simulatePolicy', 'c1', 'agent', undefined, {})).resolves.toBeUndefined();
    await expect(guard('econ_simulatePolicy', 'c1', 'agent', false, {})).resolves.toBeUndefined();
    expect(d.recordViolation).not.toHaveBeenCalled();
    expect(d.routeError).not.toHaveBeenCalled();
    expect(d.publishEvent).not.toHaveBeenCalled();
  });

  it('records, routes to korenet-compliance-errors, publishes and THROWS on execute:true', async () => {
    const d = deps();
    const guard = createExecutionGuard(d);
    await expect(guard('econ_optimizeCapital', 'corr-1', 'agent-7', true, { buckets: 3 }))
      .rejects.toThrow('econ_optimizeCapital: execution is forbidden (fail-closed)');
    expect(COMPLIANCE_TOPIC).toBe('korenet-compliance-errors');
    expect(d.recordViolation).toHaveBeenCalledWith('econ_optimizeCapital', EXECUTION_FORBIDDEN_REASON, { buckets: 3 }, 'agent-7', 'corr-1');
    expect(d.routeError).toHaveBeenCalledWith(
      'corr-1', 'ECON_EXECUTION_BLOCKED', 'Blocked execution attempt on econ_optimizeCapital — shadow-mode only',
      { tool: 'econ_optimizeCapital', agentId: 'agent-7', detail: { buckets: 3 } }, 'korenet-compliance-errors', 'compliance',
    );
    expect(d.publishEvent).toHaveBeenCalledWith({ eventType: 'ECON_POLICY_VIOLATION', correlationId: 'corr-1', agentId: 'agent-7', detail: { tool: 'econ_optimizeCapital', buckets: 3 } });
  });

  it('still routes and throws when the violation record cannot be written (DB down)', async () => {
    for (const recordViolation of [
      jest.fn(async () => { throw new Error('SQL unavailable'); }),
      jest.fn(() => { throw new Error('pool not configured'); }),
    ]) {
      const d = deps({ recordViolation });
      const guard = createExecutionGuard(d);
      await expect(guard('econ_analyzeLiquidity', 'c2', 'a', true, {})).rejects.toThrow(/execution is forbidden/);
      expect(d.routeError).toHaveBeenCalledWith('c2', 'ECON_EXECUTION_BLOCKED', expect.any(String), expect.anything(), COMPLIANCE_TOPIC, 'compliance');
    }
  });
});
