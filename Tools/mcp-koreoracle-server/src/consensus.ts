/**
 * Multi-source price consensus (G-P2-009).
 *
 * MAD-robust outlier rejection removes disagreeing SAMPLES inside one provider's
 * window. It cannot detect a provider that is uniformly wrong: a single
 * compromised or mis-configured upstream is the majority of its own sample set
 * and passes MAD cleanly. Price integrity therefore requires agreement BETWEEN
 * INDEPENDENT PROVIDERS, proven here rather than asserted.
 *
 * INVARIANTS (all fail-closed — there is no single-source fallback path):
 *   • Each provider is cleaned independently by cleanPriceFeed, so the existing
 *     MAD filter and staleness cap apply unchanged, per provider.
 *   • Providers that declare the same operator are NOT independent and collapse
 *     to one consensus vote. Independence is declared, never inferred.
 *   • A consensus price is emitted only when at least `minIndependentSources`
 *     (hard floor 2) independent operators agree within `toleranceBps`.
 *   • Operators outside tolerance are discarded and the count is re-checked, so
 *     a disagreement can never collapse the quorum down to a single survivor.
 */

import { cleanPriceFeed, type FeedOptions, type RawSample } from './priceFeed.js';

/** Lowest independent-source count this module will ever honour. */
export const MIN_INDEPENDENT_SOURCES_FLOOR = 2;

/** Bound on tolerance re-convergence passes; each pass drops >=1 operator. */
const MAX_TOLERANCE_PASSES = 32;

export interface SourceFeed {
  /** Provider identifier, e.g. "kraken". */
  source: string;
  /**
   * Independence domain. Two providers sharing an operator (a reseller and its
   * upstream) count as one vote. Defaults to `source`.
   */
  operator?: string;
  samples: RawSample[];
}

export interface ConsensusOptions {
  feed: FeedOptions;
  minIndependentSources: number;
  /** Maximum deviation from the consensus median, in basis points. */
  toleranceBps: number;
}

export interface AcceptedSource {
  source: string;
  operator: string;
  twap: number;
  stalenessSeconds: number;
  kept: number;
  rejected: number;
}

export interface DiscardedSource {
  source: string;
  operator: string;
  reason: string;
}

export interface ConsensusResult {
  price: number;
  independentSources: number;
  toleranceBps: number;
  maxDeviationBps: number;
  spreadBps: number;
  accepted: AcceptedSource[];
  discarded: DiscardedSource[];
  operators: string[];
}

export class ConsensusError extends Error {
  readonly discarded: DiscardedSource[];

  constructor(message: string, discarded: DiscardedSource[] = []) {
    super(message);
    this.name = 'ConsensusError';
    this.discarded = discarded;
  }
}

function median(values: number[]): number {
  const sorted = [...values].sort((left, right) => left - right);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

function deviationBps(value: number, reference: number): number {
  if (reference === 0) {
    return value === 0 ? 0 : Number.POSITIVE_INFINITY;
  }
  return Math.abs((value - reference) / reference) * 10000;
}

function describe(discarded: DiscardedSource[]): string {
  if (discarded.length === 0) return 'none';
  return discarded.map((entry) => `${entry.source}: ${entry.reason}`).join('; ');
}

/**
 * Groups declared provider feeds into independent feeds keyed by operator.
 * Feeds whose `samples` array is empty are preserved so the caller reports them
 * as discarded rather than silently losing the provider.
 */
export function groupSamplesBySource(samples: RawSample[]): SourceFeed[] {
  const bySource = new Map<string, RawSample[]>();
  for (const sample of samples) {
    const source = sample.source;
    if (typeof source !== 'string' || source.trim().length === 0) {
      throw new ConsensusError(
        'KoreOracle sample has no declared source; independence cannot be established (fail-closed)'
      );
    }
    const key = source.trim();
    const bucket = bySource.get(key);
    if (bucket) {
      bucket.push(sample);
    } else {
      bySource.set(key, [sample]);
    }
  }
  return [...bySource.entries()].map(([source, sourceSamples]) => ({ source, samples: sourceSamples }));
}

export function resolvePriceConsensus(
  feeds: SourceFeed[],
  options: ConsensusOptions,
  nowMs = Date.now(),
): ConsensusResult {
  if (!Number.isFinite(options.minIndependentSources)) {
    throw new ConsensusError('minIndependentSources must be a finite number (fail-closed)');
  }
  if (options.minIndependentSources < MIN_INDEPENDENT_SOURCES_FLOOR) {
    throw new ConsensusError(
      `minIndependentSources=${options.minIndependentSources} is below the hard floor of ` +
        `${MIN_INDEPENDENT_SOURCES_FLOOR}; a single source can never establish consensus (fail-closed)`
    );
  }
  if (!Number.isFinite(options.toleranceBps) || options.toleranceBps < 0) {
    throw new ConsensusError('toleranceBps must be a finite, non-negative number (fail-closed)');
  }

  const discarded: DiscardedSource[] = [];
  const cleanedByOperator = new Map<string, AcceptedSource[]>();

  for (const feed of feeds) {
    const source = feed.source?.trim();
    if (!source) {
      throw new ConsensusError('SourceFeed.source is required (fail-closed)');
    }
    const operator = feed.operator?.trim() || source;
    try {
      const cleaned = cleanPriceFeed(feed.samples ?? [], options.feed, nowMs);
      const entry: AcceptedSource = {
        source,
        operator,
        twap: cleaned.twap,
        stalenessSeconds: cleaned.stalenessSeconds,
        kept: cleaned.kept.length,
        rejected: cleaned.rejected.length,
      };
      const bucket = cleanedByOperator.get(operator);
      if (bucket) {
        bucket.push(entry);
      } else {
        cleanedByOperator.set(operator, [entry]);
      }
    } catch (err) {
      discarded.push({
        source,
        operator,
        reason: err instanceof Error ? err.message : String(err),
      });
    }
  }

  // Collapse correlated providers: one vote per declared independence domain.
  let candidates = [...cleanedByOperator.entries()].map(([operator, entries]) => {
    const representative = entries.reduce((best, entry) =>
      entry.stalenessSeconds < best.stalenessSeconds ? entry : best
    );
    return {
      ...representative,
      operator,
      twap: entries.length === 1 ? representative.twap : median(entries.map((entry) => entry.twap)),
      source: entries.map((entry) => entry.source).sort().join('+'),
    } satisfies AcceptedSource;
  });

  if (candidates.length < options.minIndependentSources) {
    throw new ConsensusError(
      `Independent price consensus unavailable: ${candidates.length} usable independent ` +
        `source(s), need ${options.minIndependentSources} (fail-closed). Discarded: ${describe(discarded)}`,
      discarded,
    );
  }

  let consensusPrice = median(candidates.map((candidate) => candidate.twap));
  for (let pass = 0; pass < MAX_TOLERANCE_PASSES; pass++) {
    const within = candidates.filter(
      (candidate) => deviationBps(candidate.twap, consensusPrice) <= options.toleranceBps
    );
    if (within.length === candidates.length) {
      break;
    }
    for (const candidate of candidates) {
      if (!within.includes(candidate)) {
        discarded.push({
          source: candidate.source,
          operator: candidate.operator,
          reason:
            `disagrees with independent consensus by ` +
            `${deviationBps(candidate.twap, consensusPrice).toFixed(2)}bps > ${options.toleranceBps}bps`,
        });
      }
    }
    candidates = within;
    if (candidates.length < options.minIndependentSources) {
      break;
    }
    consensusPrice = median(candidates.map((candidate) => candidate.twap));
  }

  if (candidates.length < options.minIndependentSources) {
    throw new ConsensusError(
      `Independent sources do not agree within ${options.toleranceBps}bps: ` +
        `${candidates.length} source(s) remain, need ${options.minIndependentSources} (fail-closed). ` +
        `Discarded: ${describe(discarded)}`,
      discarded,
    );
  }

  const prices = candidates.map((candidate) => candidate.twap);
  const maxDeviationBps = Math.max(
    ...candidates.map((candidate) => deviationBps(candidate.twap, consensusPrice))
  );
  const spreadBps = deviationBps(Math.max(...prices), Math.min(...prices));

  return {
    price: consensusPrice,
    independentSources: candidates.length,
    toleranceBps: options.toleranceBps,
    maxDeviationBps,
    spreadBps,
    accepted: candidates,
    discarded,
    operators: candidates.map((candidate) => candidate.operator).sort(),
  };
}
