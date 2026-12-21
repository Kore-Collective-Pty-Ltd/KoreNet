/** Distinguishes a deadline breach from a genuine upstream error when classifying failures. */
export class DeadlineExceededError extends Error {
  readonly timeoutMs: number;
  readonly operation: string;

  constructor(description: string, timeoutMs: number) {
    super(`${description} timed out after ${timeoutMs}ms`);
    this.name = 'DeadlineExceededError';
    this.timeoutMs = timeoutMs;
    this.operation = description;
  }
}

export async function runWithDeadline<T>(
  operation: Promise<T>,
  timeoutMs: number,
  description: string,
): Promise<T> {
  let timer: NodeJS.Timeout | undefined;
  try {
    return await Promise.race([
      operation,
      new Promise<never>((_, reject) => {
        timer = setTimeout(
          () => reject(new DeadlineExceededError(description, timeoutMs)),
          timeoutMs,
        );
        timer.unref?.();
      }),
    ]);
  } finally {
    if (timer) clearTimeout(timer);
  }
}