import {
  groupSamplesBySource,
  resolvePriceConsensus,
  MIN_INDEPENDENT_SOURCES_FLOOR,
  type SourceFeed,
} from './consensus.js';

const nowMs = Date.parse('2026-09-13T12:00:00Z');
const feedOptions = { madZ: 3.5, minSamples: 3, maxStalenessSeconds: 60 };
const options = { feed: feedOptions, minIndependentSources: 2, toleranceBps: 50 };

function window(base: number, source?: string) {
  return [
    { price: base, timestamp: '2026-09-13T11:59:30Z', ...(source ? { source } : {}) },
    { price: base + 1, timestamp: '2026-09-13T11:59:40Z', ...(source ? { source } : {}) },
    { price: base + 2, timestamp: '2026-09-13T11:59:55Z', ...(source ? { source } : {}) },
  ];
}

function feeds(overrides: Partial<Record<'a' | 'b' | 'c', SourceFeed>> = {}): SourceFeed[] {
  return [
    overrides.a ?? { source: 'kraken', samples: window(100) },
    overrides.b ?? { source: 'coinbase', samples: window(100) },
    overrides.c ?? { source: 'bitstamp', samples: window(100) },
  ];
}

test('consensus requires agreement between independent sources', () => {
  const result = resolvePriceConsensus(feeds(), options, nowMs);
  expect(result.independentSources).toBe(3);
  expect(result.operators).toEqual(['bitstamp', 'coinbase', 'kraken']);
  expect(result.maxDeviationBps).toBe(0);
  expect(result.discarded).toEqual([]);
  expect(Number.isFinite(result.price)).toBe(true);
});

test('a single source can never satisfy consensus', () => {
  expect(() =>
    resolvePriceConsensus([{ source: 'kraken', samples: window(100) }], options, nowMs)
  ).toThrow('need 2');
});

test('correlated providers collapse to one vote and cannot fake independence', () => {
  const correlated: SourceFeed[] = [
    { source: 'kraken', operator: 'kraken', samples: window(100) },
    { source: 'kraken-eu', operator: 'kraken', samples: window(100) },
  ];
  expect(() => resolvePriceConsensus(correlated, options, nowMs)).toThrow(
    '1 usable independent source(s), need 2'
  );
});

test('configured minIndependentSources below the hard floor is rejected', () => {
  expect(MIN_INDEPENDENT_SOURCES_FLOOR).toBe(2);
  for (const min of [0, 1, -3]) {
    expect(() => resolvePriceConsensus(feeds(), { ...options, minIndependentSources: min }, nowMs)).toThrow(
      'below the hard floor'
    );
  }
});

test('a stale source raises rather than contributing a stale price', () => {
  const stale: SourceFeed = {
    source: 'bitstamp',
    samples: [
      { price: 100, timestamp: '2026-09-13T11:50:00Z' },
      { price: 101, timestamp: '2026-09-13T11:50:10Z' },
      { price: 102, timestamp: '2026-09-13T11:50:20Z' },
    ],
  };
  const result = resolvePriceConsensus(feeds({ c: stale }), options, nowMs);
  expect(result.independentSources).toBe(2);
  expect(result.discarded).toHaveLength(1);
  expect(result.discarded[0]).toMatchObject({ source: 'bitstamp' });
  expect(result.discarded[0].reason).toContain('too stale');

  // Once staleness drops the quorum below the floor, consensus fails closed.
  expect(() =>
    resolvePriceConsensus([feeds()[0], stale], options, nowMs)
  ).toThrow('need 2');
});

test('future-dated providers are discarded and cannot satisfy independent quorum', () => {
  const future: SourceFeed = {
    source: 'bitstamp',
    samples: window(100).map((sample) => ({
      ...sample,
      timestamp: '2026-09-13T12:00:01Z',
    })),
  };
  const result = resolvePriceConsensus(feeds({ c: future }), options, nowMs);
  expect(result.independentSources).toBe(2);
  expect(result.operators).toEqual(['coinbase', 'kraken']);
  expect(result.price).toBe(resolvePriceConsensus(feeds().slice(0, 2), options, nowMs).price);
  expect(result.discarded).toEqual([
    {
      source: 'bitstamp',
      operator: 'bitstamp',
      reason: 'Future KoreOracle sample timestamp (fail-closed)',
    },
  ]);
  expect(() => resolvePriceConsensus([feeds()[0], future], options, nowMs)).toThrow(
    '1 usable independent source(s), need 2',
  );
  expect(() => resolvePriceConsensus(
    [future, { ...future, source: 'coinbase' }], options, nowMs,
  )).toThrow('0 usable independent source(s), need 2');
});

test('a uniformly wrong provider is rejected even though MAD accepts its own window', () => {
  const compromised: SourceFeed = { source: 'bitstamp', samples: window(200) };
  const result = resolvePriceConsensus(feeds({ c: compromised }), options, nowMs);
  expect(result.independentSources).toBe(2);
  expect(result.operators).toEqual(['coinbase', 'kraken']);
  expect(result.discarded[0].reason).toContain('disagrees with independent consensus');
});

test('two sources that disagree cannot collapse to a single survivor', () => {
  const disagreeing: SourceFeed[] = [
    { source: 'kraken', samples: window(100) },
    { source: 'coinbase', samples: window(200) },
  ];
  expect(() => resolvePriceConsensus(disagreeing, options, nowMs)).toThrow('do not agree within 50bps');
});

test('agreement is evaluated against the declared tolerance', () => {
  const drifted: SourceFeed = { source: 'bitstamp', samples: window(100.4) };
  expect(resolvePriceConsensus(feeds({ c: drifted }), options, nowMs).independentSources).toBe(3);
  expect(
    resolvePriceConsensus(feeds({ c: drifted }), { ...options, toleranceBps: 1 }, nowMs).independentSources
  ).toBe(2);
});

test('MAD outlier rejection is preserved per source', () => {
  const withOutlier: SourceFeed = {
    source: 'bitstamp',
    samples: [...window(100), { price: 99999, timestamp: '2026-09-13T11:59:59Z' }],
  };
  const result = resolvePriceConsensus(feeds({ c: withOutlier }), options, nowMs);
  expect(result.independentSources).toBe(3);
  expect(result.accepted.find((entry) => entry.source === 'bitstamp')?.rejected).toBe(1);
});

test('samples without a declared source fail closed instead of being attributed', () => {
  expect(() => groupSamplesBySource(window(100))).toThrow('no declared source');
  expect(() => groupSamplesBySource([...window(100, 'kraken'), ...window(100)])).toThrow(
    'no declared source'
  );
});

test('grouping a flat sample array preserves per-provider partitioning', () => {
  const grouped = groupSamplesBySource([...window(100, 'kraken'), ...window(100, 'coinbase')]);
  expect(grouped.map((entry) => entry.source).sort()).toEqual(['coinbase', 'kraken']);
  expect(grouped.every((entry) => entry.samples.length === 3)).toBe(true);
  expect(resolvePriceConsensus(grouped, options, nowMs).independentSources).toBe(2);
});

test('an empty or unusable upstream payload fails closed', () => {
  expect(() => resolvePriceConsensus([], options, nowMs)).toThrow('need 2');
  expect(() =>
    resolvePriceConsensus(
      [
        { source: 'kraken', samples: [] },
        { source: 'coinbase', samples: [] },
      ],
      options,
      nowMs,
    )
  ).toThrow('No samples');
});

test('consensus result is JSON-serialisable evidence', () => {
  const result = resolvePriceConsensus(feeds(), options, nowMs);
  expect(JSON.parse(JSON.stringify(result))).toEqual(result);
});
