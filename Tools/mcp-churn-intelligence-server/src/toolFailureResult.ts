<<<<<<< HEAD
type ErrorWithDetails = Error & { cause?: unknown; code?: unknown; status?: unknown; statusCode?: unknown };
export type SerializedToolError = { name: string; message: string; code?: unknown; status?: unknown; statusCode?: unknown };
export function serializeToolErrorChain(error: unknown): SerializedToolError[] {
  const chain: SerializedToolError[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;
  for (let depth = 0; depth < 12; depth += 1) {
    if (current == null || seen.has(current)) break;
    seen.add(current);
    if (!(current instanceof Error)) {
      chain.push({ name: typeof current, message: String(current) });
      break;
    }
    const item = current as ErrorWithDetails;
    chain.push({
      name: current.name || 'Error',
      message: current.message || current.name || 'Unknown tool error',
      ...(item.code !== undefined ? { code: item.code } : {}),
      ...(item.status !== undefined ? { status: item.status } : {}),
      ...(item.statusCode !== undefined ? { statusCode: item.statusCode } : {}),
    });
    current = item.cause;
  }
  return chain;
}
export function createToolFailureResult(operation: string, correlationId: string, context: Record<string, unknown>, error: unknown) {
  const chain = serializeToolErrorChain(error);
  const primary = chain[0] ?? { name: 'Error', message: 'Unknown tool error' };
  return {
    isError: true as const,
    content: [
      {
        type: 'text' as const,
        text: JSON.stringify({
          success: false,
          status: 'ERROR',
          operation,
          correlationId,
          ...context,
          message: primary.message,
          error: primary,
          innerError: chain[1] ?? null,
          innerExceptionChain: chain.slice(1),
        }),
      },
    ],
  };
}
=======
type ErrorWithDetails = Error & { cause?: unknown; code?: unknown; status?: unknown; statusCode?: unknown };
export type SerializedToolError = { name: string; message: string; code?: unknown; status?: unknown; statusCode?: unknown };
export function serializeToolErrorChain(error: unknown): SerializedToolError[] {
  const chain: SerializedToolError[] = [];
  const seen = new Set<unknown>();
  let current: unknown = error;
  for (let depth = 0; depth < 12; depth += 1) {
    if (current == null || seen.has(current)) break;
    seen.add(current);
    if (!(current instanceof Error)) {
      chain.push({ name: typeof current, message: String(current) });
      break;
    }
    const item = current as ErrorWithDetails;
    chain.push({
      name: current.name || 'Error',
      message: current.message || current.name || 'Unknown tool error',
      ...(item.code !== undefined ? { code: item.code } : {}),
      ...(item.status !== undefined ? { status: item.status } : {}),
      ...(item.statusCode !== undefined ? { statusCode: item.statusCode } : {}),
    });
    current = item.cause;
  }
  return chain;
}
export function createToolFailureResult(operation: string, correlationId: string, context: Record<string, unknown>, error: unknown) {
  const chain = serializeToolErrorChain(error);
  const primary = chain[0] ?? { name: 'Error', message: 'Unknown tool error' };
  return {
    isError: true as const,
    content: [
      {
        type: 'text' as const,
        text: JSON.stringify({
          success: false,
          status: 'ERROR',
          operation,
          correlationId,
          ...context,
          message: primary.message,
          error: primary,
          innerError: chain[1] ?? null,
          innerExceptionChain: chain.slice(1),
        }),
      },
    ],
  };
}
>>>>>>> origin/main
