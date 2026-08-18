export type CloseableSession = {
  close: () => Promise<void> | void;
};

type SessionEntry<T extends CloseableSession> = {
  value: T;
  lastAccessedAt: number;
};

export class BoundedSessionRegistry<T extends CloseableSession> {
  private readonly entries = new Map<string, SessionEntry<T>>();

  constructor(
    private readonly maxSessions: number,
    private readonly ttlMs: number,
    private readonly now: () => number = Date.now
  ) {
    if (!Number.isInteger(maxSessions) || maxSessions < 1) {
      throw new Error('maxSessions must be a positive integer');
    }
    if (!Number.isFinite(ttlMs) || ttlMs < 1) {
      throw new Error('ttlMs must be positive');
    }
  }

  get size(): number {
    return this.entries.size;
  }

  get(sessionId: string): T | undefined {
    const entry = this.entries.get(sessionId);
    if (!entry) return undefined;
    entry.lastAccessedAt = this.now();
    return entry.value;
  }

  add(sessionId: string, value: T): void {
    if (!this.entries.has(sessionId) && this.entries.size >= this.maxSessions) {
      throw new Error('MCP_SESSION_CAPACITY_EXCEEDED');
    }
    this.entries.set(sessionId, { value, lastAccessedAt: this.now() });
  }

  delete(sessionId: string): boolean {
    return this.entries.delete(sessionId);
  }

  async pruneExpired(): Promise<number> {
    const cutoff = this.now() - this.ttlMs;
    const expired = [...this.entries.entries()].filter(
      ([, entry]) => entry.lastAccessedAt <= cutoff
    );
    for (const [sessionId, entry] of expired) {
      this.entries.delete(sessionId);
      await entry.value.close();
    }
    return expired.length;
  }

  async closeAll(): Promise<void> {
    const entries = [...this.entries.values()];
    this.entries.clear();
    await Promise.allSettled(entries.map((entry) => entry.value.close()));
  }
}

export class SampledCounter {
  private lastEmittedAt = 0;
  private suppressed = 0;

  constructor(
    private readonly intervalMs: number,
    private readonly now: () => number = Date.now
  ) {}

  record(): { emit: boolean; suppressed: number } {
    const current = this.now();
    if (this.lastEmittedAt === 0 || current - this.lastEmittedAt >= this.intervalMs) {
      const suppressed = this.suppressed;
      this.lastEmittedAt = current;
      this.suppressed = 0;
      return { emit: true, suppressed };
    }
    this.suppressed += 1;
    return { emit: false, suppressed: this.suppressed };
  }
}

export type ReadinessResult = {
  ready: boolean;
  reason?: string;
  checkedAt: string;
};

export function createCachedReadinessProbe(
  probe: () => Promise<void>,
  ttlMs: number,
  timeoutMs: number,
  now: () => number = Date.now
): () => Promise<ReadinessResult> {
  let cached: { expiresAt: number; result: ReadinessResult } | undefined;
  let inFlight: Promise<ReadinessResult> | undefined;

  return async () => {
    const current = now();
    if (cached && current < cached.expiresAt) return cached.result;
    if (inFlight) return inFlight;

    inFlight = (async () => {
      let timeout: NodeJS.Timeout | undefined;
      try {
        await Promise.race([
          probe(),
          new Promise<never>((_resolve, reject) => {
            timeout = setTimeout(() => reject(new Error('GITHUB_AUTH_PROBE_TIMEOUT')), timeoutMs);
          }),
        ]);
        return { ready: true, checkedAt: new Date(now()).toISOString() };
      } catch (error: unknown) {
        return {
          ready: false,
          reason: error instanceof Error ? error.message : String(error),
          checkedAt: new Date(now()).toISOString(),
        };
      } finally {
        if (timeout) clearTimeout(timeout);
      }
    })();

    const result = await inFlight;
    cached = { expiresAt: now() + ttlMs, result };
    inFlight = undefined;
    return result;
  };
}