/**
 * CopilotStabilitySupervisor — stability layer for Benjii Prime's copilot /
 * agent operations.
 *
 * Wraps any copilot operation (agent invocation, prompt orchestration, tool
 * call) with a composed resilience posture per logical key (e.g. one per agent
 * or capability):
 *
 *   health gate  ->  circuit breaker  ->  bounded retry  ->  degraded fallback
 *
 * and tracks a rolling stability state (`stable | degraded | unstable`) so the
 * control plane can shed load, fail closed, or serve a degraded response before
 * a flapping copilot destabilises the fleet. Every transition is telemetry- and
 * error-event-emitting, and correlation-stamped.
 *
 * Fail-closed doctrine: when a key is `unstable` (breaker open) and no fallback
 * is supplied, `execute` throws a `ControlPlaneError` (COPILOT_UNSTABLE) rather
 * than delegating to a copilot that is known to be failing.
 *
 * Dependency-free and deterministic-testable (injectable `now`).
 */

import type { CorrelationContext } from "../../core/contracts/correlation";
import {
  ControlPlaneError,
  err,
  ok,
  type Result,
} from "../../core/contracts/errors";
import type {
  ErrorPublisherPort,
  Logger,
  TelemetryPort,
} from "../../core/ports";
import {
  CircuitBreakerPolicy,
  RetryPolicy,
  type BreakerState,
  type RetryConfig,
} from "./policies";

export type StabilityState = "stable" | "degraded" | "unstable";

export interface CopilotStabilityConfig {
  /** Consecutive failures that trip the breaker open. */
  readonly failureThreshold: number;
  /** How long the breaker stays open before probing (half-open). */
  readonly cooldownMs: number;
  /** Retry policy applied within a single logical operation. */
  readonly retry: RetryConfig;
  /** Rolling failure rate at/above which a key is `degraded` (default 0.3). */
  readonly degradedFailureRate?: number;
  /** Size of the rolling outcome window (default 20). */
  readonly windowSize?: number;
  /** Injected clock for the breaker + timestamps (default Date.now). */
  readonly now?: () => number;
  /** Component name stamped on error events (default benjii-prime-copilot). */
  readonly component?: string;
}

export interface CopilotStabilityDeps {
  readonly telemetry?: TelemetryPort;
  readonly errors?: ErrorPublisherPort;
  readonly logger?: Logger;
}

export interface StabilitySnapshot {
  readonly key: string;
  readonly state: StabilityState;
  readonly breaker: BreakerState;
  readonly recentFailureRate: number;
  readonly totalCalls: number;
  readonly totalFailures: number;
  readonly consecutiveFailures: number;
  readonly lastError?: string;
  readonly lastChangedAt: string;
}

export interface ExecuteOptions<T> {
  /** Served when the copilot is unstable or the operation ultimately fails. */
  readonly fallback?: (ctx: CorrelationContext) => Promise<T>;
}

interface KeyState {
  readonly breaker: CircuitBreakerPolicy;
  readonly window: boolean[]; // true = success
  totalCalls: number;
  totalFailures: number;
  consecutiveFailures: number;
  lastError?: string;
  state: StabilityState;
  lastChangedAt: string;
}

const DEFAULT_DEGRADED_RATE = 0.3;
const DEFAULT_WINDOW = 20;

export class CopilotStabilitySupervisor {
  private readonly keys = new Map<string, KeyState>();
  private readonly now: () => number;
  private readonly degradedRate: number;
  private readonly windowSize: number;
  private readonly component: string;

  constructor(
    private readonly config: CopilotStabilityConfig,
    private readonly deps: CopilotStabilityDeps = {},
  ) {
    this.now = config.now ?? Date.now;
    this.degradedRate = config.degradedFailureRate ?? DEFAULT_DEGRADED_RATE;
    this.windowSize = config.windowSize ?? DEFAULT_WINDOW;
    this.component = config.component ?? "benjii-prime-copilot";
  }

  /**
   * Health gate: cheap precheck without executing anything. Returns a
   * fail-closed error result when the key is unstable so callers can avoid
   * delegating to a known-failing copilot.
   */
  guard(ctx: CorrelationContext, key: string): Result<StabilityState> {
    const ks = this.keyState(key);
    const state = this.deriveState(ks);
    if (state === "unstable") {
      return err(
        new ControlPlaneError(
          `copilot key '${key}' is unstable (circuit open)`,
          "COPILOT_UNSTABLE",
          "infrastructure",
          "HIGH",
          ctx.correlationId,
          true,
          { key, breaker: ks.breaker.state },
        ),
      );
    }
    return ok(state);
  }

  /**
   * Execute a copilot operation under the full stability posture. On instability
   * or ultimate failure, serves the fallback if provided; otherwise fails closed.
   */
  async execute<T>(
    ctx: CorrelationContext,
    key: string,
    operation: (ctx: CorrelationContext) => Promise<T>,
    options: ExecuteOptions<T> = {},
  ): Promise<T> {
    const ks = this.keyState(key);
    const span = this.deps.telemetry?.startSpan("copilot.stability.execute", ctx);
    span?.setTag("key", key);

    // Health gate — breaker open blocks the call (fail-closed).
    if (!ks.breaker.canProceed()) {
      span?.setTag("blocked", true);
      this.deps.telemetry?.counter("copilot.stability.blocked", 1, { key });
      if (options.fallback) {
        span?.setTag("outcome", "fallback_blocked");
        span?.end();
        return this.runFallback(ctx, key, options.fallback);
      }
      span?.setTag("outcome", "unstable");
      span?.end();
      await this.publishUnstable(ctx, key, "circuit open — call blocked");
      throw new ControlPlaneError(
        `copilot key '${key}' is unstable (circuit open); call blocked`,
        "COPILOT_UNSTABLE",
        "infrastructure",
        "HIGH",
        ctx.correlationId,
        true,
        { key },
      );
    }

    const retry = new RetryPolicy(this.config.retry);
    try {
      const value = await retry.execute(() => operation(ctx));
      this.recordOutcome(ctx, key, true);
      this.deps.telemetry?.counter("copilot.stability.success", 1, { key });
      span?.setTag("outcome", "success");
      span?.end();
      return value;
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      this.recordOutcome(ctx, key, false, message);
      this.deps.telemetry?.counter("copilot.stability.failure", 1, { key });
      if (error instanceof Error) span?.recordError(error);
      if (options.fallback) {
        span?.setTag("outcome", "fallback_failure");
        span?.end();
        return this.runFallback(ctx, key, options.fallback);
      }
      span?.setTag("outcome", "failure");
      span?.end();
      throw error;
    }
  }

  /** Current snapshot for a single key (creates a clean entry if unseen). */
  snapshot(key: string): StabilitySnapshot {
    const ks = this.keyState(key);
    return this.toSnapshot(key, ks);
  }

  /** Snapshots for every key seen so far. */
  snapshots(): StabilitySnapshot[] {
    return [...this.keys.entries()].map(([key, ks]) => this.toSnapshot(key, ks));
  }

  // ── internals ─────────────────────────────────────────────────────────
  private keyState(key: string): KeyState {
    let ks = this.keys.get(key);
    if (!ks) {
      ks = {
        breaker: new CircuitBreakerPolicy({
          failureThreshold: this.config.failureThreshold,
          cooldownMs: this.config.cooldownMs,
          now: this.now,
        }),
        window: [],
        totalCalls: 0,
        totalFailures: 0,
        consecutiveFailures: 0,
        state: "stable",
        lastChangedAt: new Date(this.now()).toISOString(),
      };
      this.keys.set(key, ks);
    }
    return ks;
  }

  private recordOutcome(
    ctx: CorrelationContext,
    key: string,
    success: boolean,
    errorMessage?: string,
  ): void {
    const ks = this.keyState(key);
    ks.totalCalls += 1;
    ks.window.push(success);
    if (ks.window.length > this.windowSize) ks.window.shift();

    if (success) {
      ks.consecutiveFailures = 0;
      ks.breaker.onSuccess();
    } else {
      ks.totalFailures += 1;
      ks.consecutiveFailures += 1;
      ks.lastError = errorMessage ?? "unknown error";
      ks.breaker.onFailure();
    }

    const previous = ks.state;
    const next = this.deriveState(ks);
    if (next !== previous) {
      ks.state = next;
      ks.lastChangedAt = new Date(this.now()).toISOString();
      this.onStateChange(ctx, key, previous, next, ks);
    }
  }

  private deriveState(ks: KeyState): StabilityState {
    const breakerState = ks.breaker.state;
    if (breakerState === "open") return "unstable";
    if (breakerState === "half-open") return "degraded";
    return this.failureRate(ks) >= this.degradedRate ? "degraded" : "stable";
  }

  private failureRate(ks: KeyState): number {
    if (ks.window.length === 0) return 0;
    const failures = ks.window.filter((ok_) => !ok_).length;
    return failures / ks.window.length;
  }

  private onStateChange(
    ctx: CorrelationContext,
    key: string,
    from: StabilityState,
    to: StabilityState,
    ks: KeyState,
  ): void {
    this.deps.telemetry?.counter("copilot.stability.state_change", 1, {
      key,
      from,
      to,
    });
    this.deps.logger?.warn("copilot stability state changed", {
      key,
      from,
      to,
      correlationId: ctx.correlationId,
      breaker: ks.breaker.state,
    });
    if (to === "unstable") {
      void this.publishUnstable(ctx, key, ks.lastError ?? "circuit opened");
    }
  }

  private async publishUnstable(
    ctx: CorrelationContext,
    key: string,
    reason: string,
  ): Promise<void> {
    if (!this.deps.errors) return;
    try {
      await this.deps.errors.publishError(ctx, {
        errorCode: "COPILOT_UNSTABLE",
        message: `copilot key '${key}' unstable: ${reason}`,
        category: "infrastructure",
        component: this.component,
        retryable: true,
        context: { key },
      });
    } catch (publishError) {
      // Telemetry/error emission must never break the copilot path.
      this.deps.logger?.error("failed to publish copilot instability event", {
        key,
        error:
          publishError instanceof Error
            ? publishError.message
            : String(publishError),
      });
    }
  }

  private async runFallback<T>(
    ctx: CorrelationContext,
    key: string,
    fallback: (ctx: CorrelationContext) => Promise<T>,
  ): Promise<T> {
    this.deps.telemetry?.counter("copilot.stability.fallback", 1, { key });
    this.deps.logger?.warn("copilot stability serving degraded fallback", {
      key,
      correlationId: ctx.correlationId,
    });
    return fallback(ctx);
  }

  private toSnapshot(key: string, ks: KeyState): StabilitySnapshot {
    return {
      key,
      state: this.deriveState(ks),
      breaker: ks.breaker.state,
      recentFailureRate: this.failureRate(ks),
      totalCalls: ks.totalCalls,
      totalFailures: ks.totalFailures,
      consecutiveFailures: ks.consecutiveFailures,
      ...(ks.lastError ? { lastError: ks.lastError } : {}),
      lastChangedAt: ks.lastChangedAt,
    };
  }
}
