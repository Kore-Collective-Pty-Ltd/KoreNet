/**
 * Fail-closed execution guard (SAFE REPLACEMENT PATTERN) for the Economic Brain.
 *
 * The server has no execution surface. If a caller attempts to drive execution
 * (`execute: true`), the attempt is recorded as a policy violation (best
 * effort), routed to the compliance error topic, published as a policy-violation
 * event, and the call THROWS — only shadow-mode analysis is ever returned.
 */

export const COMPLIANCE_TOPIC = 'korenet-compliance-errors';
export const EXECUTION_FORBIDDEN_REASON = 'financial execution is forbidden on the Economic Brain (shadow-mode only)';

export interface ExecutionGuardDeps {
  recordViolation(tool: string, reason: string, detail: Record<string, unknown>, agentId: string, correlationId: string): Promise<unknown>;
  routeError(correlationId: string, errorCode: string, message: string, context: unknown, topic: string, category: string): Promise<void>;
  publishEvent(evt: { eventType: string; correlationId: string; agentId: string; detail: Record<string, unknown> }): Promise<void>;
}

export type AssertNoExecution = (tool: string, correlationId: string, agentId: string, execute: boolean | undefined, detail: Record<string, unknown>) => Promise<void>;

export function createExecutionGuard(deps: ExecutionGuardDeps): AssertNoExecution {
  return async (tool, correlationId, agentId, execute, detail) => {
    if (!execute) return;
    await Promise.resolve()
      .then(() => deps.recordViolation(tool, EXECUTION_FORBIDDEN_REASON, detail, agentId, correlationId))
      .catch(() => undefined);
    await deps.routeError(correlationId, 'ECON_EXECUTION_BLOCKED', `Blocked execution attempt on ${tool} — shadow-mode only`, { tool, agentId, detail }, COMPLIANCE_TOPIC, 'compliance');
    await deps.publishEvent({ eventType: 'ECON_POLICY_VIOLATION', correlationId, agentId, detail: { tool, ...detail } });
    throw new Error(`${tool}: execution is forbidden (fail-closed). This server produces shadow-mode analysis only.`);
  };
}
