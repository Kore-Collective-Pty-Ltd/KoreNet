import { cleanPriceFeed } from './priceFeed.js';
import type { RawSample } from './priceFeed.js';

const nowMs = Date.parse('2026-09-13T12:00:00Z');
const options = { madZ: 3.5, minSamples: 3, maxStalenessSeconds: 60 };
const validationError = /(?:invalid|must be|must contain|must have).*fail-closed/i;

function samples(): RawSample[] {
  return [
    { price: 100, timestamp: '2026-09-13T11:59:30Z' },
    { price: 101, timestamp: '2026-09-13T11:59:40Z' },
    { price: 102, timestamp: '2026-09-13T11:59:55Z' },
  ];
}

test('rejects every nonfinite price even when enough valid samples remain', () => {
  for (const price of [NaN, Infinity, -Infinity]) {
    for (const index of [0, 1, 2, 3]) {
      const input = samples();
      input.splice(index, 0, { price, timestamp: '2026-09-13T11:59:50Z' });
      expect(() => cleanPriceFeed(input, options, nowMs)).toThrow(validationError);
    }
  }
});

test('rejects zero and negative prices instead of treating them as removable outliers', () => {
  for (const price of [0, -0, -1, -Number.MAX_VALUE]) {
    const input = [...samples(), { price, timestamp: '2026-09-13T11:59:50Z' }];
    expect(() => cleanPriceFeed(input, options, nowMs)).toThrow(validationError);
  }
});

test('rejects nonfinite and nonpositive MAD bounds as invalid configuration', () => {
  for (const madZ of [NaN, Infinity, -Infinity, 0, -1]) {
    expect(() => cleanPriceFeed(samples(), { ...options, madZ }, nowMs)).toThrow(
      validationError,
    );
  }
});

test('requires a finite positive integer minimum sample count', () => {
  for (const minSamples of [NaN, Infinity, -Infinity, 0, -1, 1.5]) {
    expect(() => cleanPriceFeed(samples(), { ...options, minSamples }, nowMs)).toThrow(
      validationError,
    );
  }
});

test('rejects nonfinite and nonpositive freshness bounds as invalid configuration', () => {
  for (const maxStalenessSeconds of [NaN, Infinity, -Infinity, 0, -1]) {
    expect(() =>
      cleanPriceFeed(samples(), { ...options, maxStalenessSeconds }, nowMs),
    ).toThrow(validationError);
  }
});

test('rejects an empty feed explicitly even with a one-sample minimum', () => {
  expect(() => cleanPriceFeed([], { ...options, minSamples: 1 }, nowMs)).toThrow(
    'No samples returned from KoreOracle (fail-closed)',
  );
});

test('rejects sparse arrays with a controlled sample-validation error, not a TypeError', () => {
  for (const index of [0, 1, 2, 3]) {
    const input = samples();
    input.splice(index, 0, { price: 101, timestamp: '2026-09-13T11:59:50Z' });
    delete input[index];
    expect(() => cleanPriceFeed(input, options, nowMs)).toThrow(
      /(?:invalid|sparse|missing).*sample.*fail-closed/i,
    );
  }
  expect(() => cleanPriceFeed(new Array<RawSample>(3), options, nowMs)).toThrow(
    /(?:invalid|sparse|missing).*sample.*fail-closed/i,
  );
});

test('enforces the minimum on actual retained samples before and after outlier removal', () => {
  for (const count of [1, 2]) {
    expect(() => cleanPriceFeed(samples().slice(0, count), options, nowMs)).toThrow(
      `Not enough samples after MAD filter: kept=${count} min=3 (fail-closed)`,
    );
  }
  const input = [
    ...samples(),
    { price: 10000, timestamp: '2026-09-13T11:59:59Z' },
  ];
  expect(() => cleanPriceFeed(input, { ...options, minSamples: 4 }, nowMs)).toThrow(
    'Not enough samples after MAD filter: kept=3 min=4 (fail-closed)',
  );
});

test('is repeatable and permutation invariant for distinct timestamps without mutating inputs', () => {
  const original = samples();
  const permutations = [
    [0, 1, 2], [0, 2, 1], [1, 0, 2],
    [1, 2, 0], [2, 0, 1], [2, 1, 0],
  ];
  const frozenOptions = Object.freeze({ ...options });
  for (const order of permutations) {
    const input = order.map((index) => Object.freeze({ ...original[index] }));
    const snapshot = input.map((sample) => ({ ...sample }));
    Object.freeze(input);
    const first = cleanPriceFeed(input, frozenOptions, nowMs);
    expect(cleanPriceFeed(input, frozenOptions, nowMs)).toEqual(first);
    expect(first).toEqual({
      twap: (100 * 10 + 101 * 15 + 102 * 5) / 30,
      kept: original,
      rejected: [],
      median: 101,
      mad: 1,
      stalenessSeconds: 5,
      evidence: options,
    });
    expect(input).toEqual(snapshot);
    expect(frozenOptions).toEqual(options);
  }
});

test('fails closed when finite positive prices overflow intermediate arithmetic', () => {
  for (const count of [3, 4]) {
    const input = Array.from({ length: count }, () => ({
      price: Number.MAX_VALUE,
      timestamp: '2026-09-13T11:59:55Z',
    }));
    expect(() => cleanPriceFeed(input, options, nowMs)).toThrow(
      /(?:invalid|nonfinite|non-finite|overflow|finite).*fail-closed/i,
    );
  }
});