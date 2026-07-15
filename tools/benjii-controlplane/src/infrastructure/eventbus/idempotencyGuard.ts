/**
 * IdempotencyGuard (enhancement #26) — consumer-side exactly-once *effect*
 * protection on at-least-once delivery.
 *
 * The Service Bus adapter sets `messageId` for broker duplicate-detection and
 * the in-memory bus dedups on publish, but neither protects a handler's
 * SIDE EFFECT when a message is redelivered after a lock expiry, or re-driven
 * from the DLQ (see DeadLetterReplayService). This guard wraps the effect-ful
 * work of a handler so a given `envelope.id` runs at most once within the store
 * retention window.
 *
 * Store-failure policy is an explicit, per-call trade-off:
 *   - failClosed=true  (default): a store error BLOCKS execution (safest for
 *     state-changing effects — never risk a duplicate mutation). Fail-closed.
 *   - failClosed=false: a store error ALLOWS execution (acceptable for
 *     idempotent/read-only effects such as telemetry, where an occasional
 *     duplicate is cheaper than dropping the work).
 *
 * Interface-first + DI: the store is a port so production can back it with an
 * Azure Table (e.g. the RunbookApprovalNonces pattern) while tests use the
 * in-memory implementation below.
 */

/** Pluggable dedup store. Implementations MUST be safe for concurrent callers. */
export interface ProcessedStore {
  /** True if `id` has already been recorded (and not yet expired). */
  has(id: string): Promise<boolean>;
  /** Record `id`, retained for at least `ttlMs`. Idempotent. */
  add(id: string, ttlMs: number): Promise<void>;
}

export interface IdempotencyOptions {
  /** Retention window for the id. Default 24h. */
  readonly ttlMs?: number;
  /**
   * When a store operation throws: true = block (fail-closed, default),
   * false = proceed (fail-open, for idempotent/read-only effects).
   */
  readonly failClosed?: boolean;
}

export type IdempotencyResult<T> =
  | { readonly executed: true; readonly deduped: false; readonly value: T }
  | { readonly executed: false; readonly deduped: true };

const DEFAULT_TTL_MS = 24 * 60 * 60 * 1000;

/** Raised when the dedup store is unavailable and the call is fail-closed. */
export class IdempotencyStoreUnavailable extends Error {
  constructor(
    readonly id: string,
    readonly reason: unknown,
  ) {
    super(`idempotency store unavailable for id ${id}`);
    this.name = "IdempotencyStoreUnavailable";
  }
}

export class IdempotencyGuard {
  constructor(
    private readonly store: ProcessedStore,
    private readonly defaults: IdempotencyOptions = {},
  ) {}

  /**
   * Run `fn` at most once for `id`. If `id` was already processed, `fn` is not
   * invoked and `{ executed: false, deduped: true }` is returned. The id is only
   * recorded AFTER `fn` succeeds, so a failed handler is safely retried.
   */
  async once<T>(
    id: string,
    fn: () => Promise<T>,
    options: IdempotencyOptions = {},
  ): Promise<IdempotencyResult<T>> {
    const ttlMs = options.ttlMs ?? this.defaults.ttlMs ?? DEFAULT_TTL_MS;
    const failClosed = options.failClosed ?? this.defaults.failClosed ?? true;

    let seen: boolean;
    try {
      seen = await this.store.has(id);
    } catch (storeError) {
      if (failClosed) throw new IdempotencyStoreUnavailable(id, storeError);
      seen = false; // fail-open: treat as not-seen and proceed.
    }
    if (seen) {
      return { executed: false, deduped: true };
    }

    // Execute the effect BEFORE recording, so a throwing handler is retryable.
    const value = await fn();

    try {
      await this.store.add(id, ttlMs);
    } catch (storeError) {
      // The effect already ran. If fail-closed we surface the recording failure
      // so the caller does NOT ack the message (it will redeliver and dedup
      // once the store recovers); if fail-open we swallow it.
      if (failClosed) throw new IdempotencyStoreUnavailable(id, storeError);
    }
    return { executed: true, deduped: false, value };
  }
}

/**
 * In-memory ProcessedStore with lazy TTL expiry. Suitable for a single replica
 * / tests. For multi-replica production, back the guard with a shared store
 * (Azure Table / Redis) so dedup holds across pods.
 */
export class InMemoryProcessedStore implements ProcessedStore {
  private readonly expiries = new Map<string, number>();

  constructor(private readonly now: () => number = () => Date.now()) {}

  async has(id: string): Promise<boolean> {
    const expiry = this.expiries.get(id);
    if (expiry === undefined) return false;
    if (expiry <= this.now()) {
      this.expiries.delete(id);
      return false;
    }
    return true;
  }

  async add(id: string, ttlMs: number): Promise<void> {
    this.expiries.set(id, this.now() + ttlMs);
  }

  /** Test/maintenance helper: drop expired entries. */
  prune(): void {
    const t = this.now();
    for (const [id, expiry] of this.expiries) {
      if (expiry <= t) this.expiries.delete(id);
    }
  }
}
