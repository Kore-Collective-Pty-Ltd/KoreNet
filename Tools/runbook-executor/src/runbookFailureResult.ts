type ErrorWithDetails = Error & {
  cause?: unknown;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
};

export type SerializedRunbookError = {
  name: string;
  message: string;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
};

export function serializeRunbookErrorChain(error: unknown): SerializedRunbookError[] {
  const chain: SerializedRunbookError[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;

  for (let depth = 0; depth < 12; depth += 1) {
    if (current === undefined || current === null || seen.has(current)) break;
    seen.add(current);

    if (!(current instanceof Error)) {
      chain.push({
        name: current === null ? 'null' : typeof current,
        message: String(current),
      });
      break;
    }

    const detailed = current as ErrorWithDetails;
    chain.push({
      name: current.name || 'Error',
      message: current.message || current.name || 'Unknown runbook error',
      ...(detailed.code !== undefined ? { code: detailed.code } : {}),
      ...(detailed.status !== undefined ? { status: detailed.status } : {}),
      ...(detailed.statusCode !== undefined ? { statusCode: detailed.statusCode } : {}),
    });
    current = detailed.cause;
  }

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