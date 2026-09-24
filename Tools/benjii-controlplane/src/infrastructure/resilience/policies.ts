/**
 * Resilience primitives — RetryPolicy (exponential backoff + full jitter) and
 * CircuitBreakerPolicy (closed/open/half-open per key). Both are dependency-free
 * and deterministic-testable (injectable sleep/clock/random).
 */

export interface RetryConfig {
  readonly maxAttempts: number;
  readonly baseDelayMs: number;
  readonly maxDelayMs: number;
  /** Decides if an error is worth retrying (default: all). */
  readonly retryable?: (error: unknown) => boolean;
  /** Injected for tests; defaults to setTimeout. */
  readonly sleep?: (ms: number) => Promise<void>;
  /** Injected for tests; defaults to Math.random. */
  readonly random?: () => number;
}

const defaultSleep = (ms: number): Promise<void> =>
  new Promise((r) => setTimeout(r, ms));

export class RetryPolicy {
  private readonly cfg: Required<Omit<RetryConfig, "retryable">> &
    Pick<RetryConfig, "retryable">;

  constructor(cfg: RetryConfig) {
    this.cfg = {
      maxAttempts: cfg.maxAttempts,
      baseDelayMs: cfg.baseDelayMs,
      maxDelayMs: cfg.maxDelayMs,
      sleep: cfg.sleep ?? defaultSleep,
      random: cfg.random ?? Math.random,
      ...(cfg.retryable ? { retryable: cfg.retryable } : {}),
    };
  }

  async execute<T>(fn: (attempt: number) => Promise<T>): Promise<T> {
    let lastError: unknown;
    for (let attempt = 1; attempt <= this.cfg.maxAttempts; attempt++) {
      try {
        return await fn(attempt);
      } catch (error) {
        lastError = error;
        const isRetryable = this.cfg.retryable ? this.cfg.retryable(error) : true;
        if (!isRetryable || attempt === this.cfg.maxAttempts) break;
        await this.cfg.sleep(this.delayFor(attempt));
      }
    }
    throw lastError;
  }

  /** Exponential backoff with full jitter, capped at maxDelayMs. */
  delayFor(attempt: number): number {
    const exp = Math.min(
      this.cfg.maxDelayMs,
      this.cfg.baseDelayMs * 2 ** (attempt - 1),
    );
    return Math.floor(this.cfg.random() * exp);
  }
}

export type BreakerState = "closed" | "open" | "half-open";

export interface CircuitBreakerConfig {
  readonly failureThreshold: number;
  readonly cooldownMs: number;
  readonly now?: () => number;
}

/** Per-key circuit breaker (e.g. one per agentId). Fail-closed when open. */
export class CircuitBreakerPolicy {
  private failures = 0;
  private openedAt = 0;
  private stateInternal: BreakerState = "closed";
  private readonly now: () => number;

  constructor(private readonly cfg: CircuitBreakerConfig) {
    this.now = cfg.now ?? Date.now;
  }

  get state(): BreakerState {
    if (this.stateInternal === "open" && this.now() - this.openedAt >= this.cfg.cooldownMs) {
      this.stateInternal = "half-open";
    }
    return this.stateInternal;
  }

  /** True if a call may proceed. */
  canProceed(): boolean {
    return this.state !== "open";
  }

  onSuccess(): void {
    this.failures = 0;
    this.stateInternal = "closed";
  }

  onFailure(): void {
    this.failures += 1;
    if (this.failures >= this.cfg.failureThreshold) {
      this.stateInternal = "open";
      this.openedAt = this.now();
    }
  }

  async execute<T>(fn: () => Promise<T>): Promise<T> {
    if (!this.canProceed()) {
      throw new Error("circuit open");
    }
    try {
      const result = await fn();
      this.onSuccess();
      return result;
    } catch (error) {
      this.onFailure();
      throw error;
    }
  }
}
