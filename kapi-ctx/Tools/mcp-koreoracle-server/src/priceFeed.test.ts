import { cleanPriceFeed } from './priceFeed.js';

const nowMs = Date.parse('2026-09-13T12:00:00Z');
const options = { madZ: 3.5, minSamples: 3, maxStalenessSeconds: 60 };

function samples() {
  return [
    { price: 102, timestamp: '2026-09-13T11:59:55Z' },
    { price: 100, timestamp: '2026-09-13T11:59:30Z' },
    { price: 101, timestamp: '2026-09-13T11:59:40Z' },
  ];
}

test('valid samples preserve interval-weighted TWAP, freshness and JSON numbers', () => {
  const input = samples();
  const original = input.slice();
  const feed = cleanPriceFeed(input, options, nowMs);
  expect(feed.twap).toBe((100 * 10 + 101 * 15 + 102 * 5) / 30);
  expect(feed.stalenessSeconds).toBe(5);
  expect(feed.kept.map((sample) => sample.price)).toEqual([100, 101, 102]);
  expect(feed.rejected).toEqual([]);
  expect(input).toEqual(original);
  expect(JSON.parse(JSON.stringify(feed)).twap).toBe(feed.twap);
});

test('valid timestamps retain MAD outlier rejection', () => {
  const outlier = { price: 10000, timestamp: '2026-09-13T11:59:59Z' };
  const feed = cleanPriceFeed([...samples(), outlier], options, nowMs);
  expect(feed.rejected).toEqual([outlier]);
  expect(feed.twap).toBe(cleanPriceFeed(samples(), options, nowMs).twap);
});

test('valid but stale timestamps still fail freshness', () => {
  expect(() => cleanPriceFeed(samples(), options, nowMs + 60000)).toThrow('too stale');
});

test.each(['not-a-date', '', '2026-99-99T12:00:00Z', '+999999-01-01T00:00:00Z'])(
  'rejects nonfinite parsed timestamp %p before producing a feed',
  (timestamp) => {
    expect(Number.isFinite(Date.parse(timestamp))).toBe(false);
    for (const index of [0, 1, 2]) {
      const input = samples();
      input[index].timestamp = timestamp;
      expect(() => cleanPriceFeed(input, options, nowMs)).toThrow('Invalid KoreOracle sample timestamp');
    }
  },
);

test('rejects an invalid timestamp even on a price that MAD would discard', () => {
  const input = [...samples(), { price: 10000, timestamp: 'invalid' }];
  expect(() => cleanPriceFeed(input, options, nowMs)).toThrow('Invalid KoreOracle sample timestamp');
});

test.each([0, 1, 2])('rejects a future timestamp at sample index %p', (index) => {
  const input = samples();
  input[index].timestamp = '2026-09-13T12:00:00.001Z';
  expect(() => cleanPriceFeed(input, options, nowMs)).toThrow('Future KoreOracle sample timestamp');
});

test('rejects a future timestamp even on a price that MAD would discard', () => {
  const input = [...samples(), { price: 10000, timestamp: '2026-09-13T12:00:01Z' }];
  expect(() => cleanPriceFeed(input, options, nowMs)).toThrow('Future KoreOracle sample timestamp');
});

test('accepts a sample timestamp exactly at the evaluation time', () => {
  const input = samples();
  input[0].timestamp = '2026-09-13T12:00:00Z';
  const feed = cleanPriceFeed(input, options, nowMs);
  expect(feed.stalenessSeconds).toBe(0);
  expect(feed.kept).toHaveLength(3);
  expect(Number.isFinite(feed.twap)).toBe(true);
});

test.each([NaN, Infinity, -Infinity])('rejects a nonfinite evaluation time %p', (evaluationTime) => {
  expect(() => cleanPriceFeed(samples(), options, evaluationTime)).toThrow(
    'Invalid KoreOracle evaluation time',
  );
});

test('empty and insufficient sample controls remain fail-closed', () => {
  expect(() => cleanPriceFeed([], options, nowMs)).toThrow('No samples');
  expect(() => cleanPriceFeed(samples().slice(0, 2), options, nowMs)).toThrow('Not enough samples');
});