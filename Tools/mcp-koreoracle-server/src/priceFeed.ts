export interface RawSample {
  price: number;
  timestamp: string;
  /** Upstream provider that produced this sample, when the feed declares it. */
  source?: string;
}

export interface FeedOptions {
  madZ: number;
  minSamples: number;
  maxStalenessSeconds: number;
}

function median(values: number[]): number {
  const sorted = [...values].sort((left, right) => left - right);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1
    ? sorted[middle]
    : (sorted[middle - 1] + sorted[middle]) / 2;
}

export function cleanPriceFeed(
  samples: RawSample[],
  options: FeedOptions,
  nowMs = Date.now(),
) {
  if (samples.length === 0) {
    throw new Error('No samples returned from KoreOracle (fail-closed)');
  }
  for (const sample of samples) {
    if (!Number.isFinite(Date.parse(sample.timestamp))) {
      throw new Error('Invalid KoreOracle sample timestamp (fail-closed)');
    }
  }

  const prices = samples.map((sample) => sample.price);
  const med = median(prices);
  const absDev = prices.map((price) => Math.abs(price - med));
  const mad = median(absDev);
  const kept: RawSample[] = [];
  const rejected: RawSample[] = [];
  for (const sample of samples) {
    const robustZ = mad === 0 ? 0 : (0.6745 * (sample.price - med)) / mad;
    if (Math.abs(robustZ) > options.madZ) {
      rejected.push(sample);
    } else {
      kept.push(sample);
    }
  }

  if (kept.length < options.minSamples) {
    throw new Error(
      `Not enough samples after MAD filter: kept=${kept.length} min=${options.minSamples} (fail-closed)`
    );
  }

  kept.sort((left, right) => Date.parse(left.timestamp) - Date.parse(right.timestamp));
  let totalWeight = 0;
  let weightedSum = 0;
  for (let index = 0; index < kept.length; index++) {
    const nextMs =
      index + 1 < kept.length ? Date.parse(kept[index + 1].timestamp) : nowMs;
    const weight = Math.max(1, (nextMs - Date.parse(kept[index].timestamp)) / 1000);
    totalWeight += weight;
    weightedSum += kept[index].price * weight;
  }
  const twap = weightedSum / totalWeight;
  const newest = kept[kept.length - 1];
  const stalenessSeconds = (nowMs - Date.parse(newest.timestamp)) / 1000;
  if (stalenessSeconds > options.maxStalenessSeconds) {
    throw new Error(
      `KoreOracle feed too stale: ${stalenessSeconds.toFixed(1)}s > ${options.maxStalenessSeconds}s (fail-closed)`
    );
  }

  return {
    twap,
    kept,
    rejected,
    median: med,
    mad,
    stalenessSeconds,
    evidence: options,
  };
}