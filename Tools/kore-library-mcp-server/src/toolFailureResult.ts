type ErrorWithDetails = Error & {
  cause?: unknown;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
};

export type SerializedToolError = {
  name: string;
  message: string;
  code?: unknown;
  status?: unknown;
  statusCode?: unknown;
};

export function serializeToolErrorChain(error: unknown): SerializedToolError[] {
  const chain: SerializedToolError[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;

  for (let depth = 0; depth < 12; depth += 1) {
    if (current === undefined || current === null || seen.has(current)) break;
    seen.add(current);

    if (!(current instanceof Error)) {
      chain.push({ name: typeof current, message: String(current) });
      break;
    }

    const detailed = current as ErrorWithDetails;
    chain.push({
      name: current.name || 'Error',
      message: current.message || current.name || 'Unknown tool error',
      ...(detailed.code !== undefined ? { code: detailed.code } : {}),
      ...(detailed.status !== undefined ? { status: detailed.status } : {}),
      ...(detailed.statusCode !== undefined ? { statusCode: detailed.statusCode } : {}),
    });
    current = detailed.cause;
  }

  return chain;
}

export function createToolFailureResult(
  operation: string,
  correlationId: string,
  context: Record<string, unknown>,
  error: unknown,
): { isError: true; content: Array<{ type: 'text'; text: string }> } {
  const chain = serializeToolErrorChain(error);
  const primaryError = chain[0] ?? { name: 'Error', message: 'Unknown tool error' };
  return {
    isError: true,
    content: [{
      type: 'text',
      text: JSON.stringify({
        success: false,
        status: 'ERROR',
        operation,
        correlationId,
        ...context,
        message: primaryError.message,
        error: primaryError,
        innerError: chain[1] ?? null,
        innerExceptionChain: chain.slice(1),
      }),
    }],
  };
}
