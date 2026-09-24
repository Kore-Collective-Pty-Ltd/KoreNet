/**
 * SLO framework — computes the reliability metrics the control plane tracks:
 * success rate, error rate, latency percentiles, and error-budget burn (for
 * burn-rate alerting). Pure functions over observed samples; wire the outputs to
 * the TelemetryPort + alert rules.
 */

export interface SloTarget {
  /** e.g. 0.999 for three-nines. */
  readonly successObjective: number;
  /** Latency SLO in ms at the given percentile. */
  readonly latencyP99Ms?: number;
}

export interface SloWindow {
  readonly total: number;
  readonly failures: number;
  readonly latenciesMs: readonly number[];
}

export interface SloReport {
  readonly successRate: number;
  readonly errorRate: number;
  readonly p50Ms: number;
  readonly p95Ms: number;
  readonly p99Ms: number;
  readonly errorBudgetRemaining: number;
  readonly burnRate: number;
  readonly latencyObjectiveMet: boolean;
  readonly meetsObjective: boolean;
}

export function percentile(values: readonly number[], p: number): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const idx = Math.min(
    sorted.length - 1,
    Math.max(0, Math.ceil((p / 100) * sorted.length) - 1),
  );
  return sorted[idx]!;
}

export class SloCalculator {
  constructor(private readonly target: SloTarget) {}

  evaluate(window: SloWindow): SloReport {
    const total = Math.max(0, window.total);
    const failures = Math.max(0, window.failures);
    const successRate = total === 0 ? 1 : (total - failures) / total;
    const errorRate = 1 - successRate;

    // Error budget: how much of the allowed failure fraction is consumed.
    const allowedErrorFraction = 1 - this.target.successObjective;
    const budgetRemaining =
      allowedErrorFraction <= 0
        ? errorRate === 0
          ? 1
          : 0
        : Math.max(0, 1 - errorRate / allowedErrorFraction);
    const burnRate =
      allowedErrorFraction <= 0 ? (errorRate > 0 ? Infinity : 0) : errorRate / allowedErrorFraction;

    const p99 = percentile(window.latenciesMs, 99);
    const latencyObjectiveMet =
      this.target.latencyP99Ms === undefined || p99 <= this.target.latencyP99Ms;

    return {
      successRate,
      errorRate,
      p50Ms: percentile(window.latenciesMs, 50),
      p95Ms: percentile(window.latenciesMs, 95),
      p99Ms: p99,
      errorBudgetRemaining: budgetRemaining,
      burnRate,
      latencyObjectiveMet,
      meetsObjective: successRate >= this.target.successObjective && latencyObjectiveMet,
    };
  }
}
