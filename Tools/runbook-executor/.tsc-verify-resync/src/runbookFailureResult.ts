type ErrorWithDetails = Error & {
  cause?: unknown;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
  errors?: unknown[];
};

export type SerializedRunbookError = {
  name: string;
  message: string;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
};

export function serializeRunbookErrorChain(error: unknown): SerializedRunbookError[] {
  const MAX_ENTRIES = 12;
  const chain: SerializedRunbookError[] = [];
  const seen = new Set<unknown>();

  function walk(current: unknown): void {
    if (chain.length >= MAX_ENTRIES) return;
    if (current === undefined || current === null || seen.has(current)) return;
    seen.add(current);

    if (!(current instanceof Error)) {
      chain.push({
        name: current === null ? 'null' : typeof current,
        message: String(current),
      });
      return;
    }

    const detailed = current as ErrorWithDetails;
    chain.push({
      name: current.name || 'Error',
      message: current.message || current.name || 'Unknown runbook error',
      ...(detailed.code !== undefined ? { code: detailed.code } : {}),
      ...(detailed.status !== undefined ? { status: detailed.status } : {}),
      ...(detailed.statusCode !== undefined ? { statusCode: detailed.statusCode } : {}),
    });

    if (Array.isArray(detailed.errors) && detailed.errors.length > 0) {
      // AggregateError (e.g. Promise.allSettled failures from publishAuditEvent)
      // has no single .cause — its diagnostic detail lives in .errors[]. Without
      // this, every Service Bus / Teams audit-delivery failure serialized as a
      // bare "Audit event delivery failed" with innerError: null.
      for (const sub of detailed.errors) {
        walk(sub);
      }
      return;
    }

    walk(detailed.cause);
  }

  walk(error);
  return chain;
}

export function createRunbookFailureResult(
  runbookId: string,
  correlationId: string,
  severity: string,
  error: unknown,
): { isError: true; content: Array<{ type: 'text'; text: string }> } {
  const chain = serializeRunbookErrorChain(error);
  const primaryError = chain[0] ?? { name: 'Error', message: 'Unknown runbook error' };

  return {
    isError: true,
    content: [{
      type: 'text',
      text: JSON.stringify({
        status: 'FAILED',
        runbookId,
        correlationId,
        severity,
        message: primaryError.message,
        error: primaryError,
        innerError: chain[1] ?? null,
        innerExceptionChain: chain.slice(1),
      }),
    }],
  };
}
