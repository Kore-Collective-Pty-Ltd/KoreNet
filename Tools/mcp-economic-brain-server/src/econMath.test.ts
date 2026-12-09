import { castNumeric, formatDec, parseDec, pgAvg, pgDiv, roundDec, selectDivScale } from './pgNumeric';
import { allocateProportional, averageText, corridorDimension, liquidityProjection, simulateSimpleInterest } from './econMath';

const d = parseDec;

describe('pgNumeric parse/format (numeric_in / numeric_out)', () => {
  it('keeps the written display scale and never emits -0 or exponents', () => {
    expect(formatDec(d('100.000000000000000000'))).toBe('100.000000000000000000');
    expect(formatDec(d('-0.05'))).toBe('-0.05');
    expect(formatDec(d('-0.000'))).toBe('0.000');
    expect(formatDec(d('12'))).toBe('12');
  });
  it('rejects float / exponent / malformed text (fail-closed)', () => {
    for (const bad of ['1e3', '.5', '5.', ' 1', '1,5', 'NaN', '0x10', '']) {
      expect(() => d(bad)).toThrow(/invalid exact decimal/);
    }
  });
});

describe('pgNumeric division reproduces PostgreSQL select_div_scale + half-away rounding', () => {
  it.each([
    ['1', '3', '0.33333333333333333333'],
    ['2', '3', '0.66666666666666666667'],
    ['10', '3', '3.3333333333333333'],
    ['1', '7', '0.14285714285714285714'],
    ['100000', '3', '33333.333333333333'],
    ['30', '365', '0.08219178082191780822'],
    ['7.5', '100', '0.07500000000000000000'],
    ['-2', '3', '-0.66666666666666666667'],
    ['0', '5', '0.00000000000000000000'],
  ])('%s / %s = %s', (a, b, expected) => {
    expect(formatDec(pgDiv(d(a), d(b)))).toBe(expected);
  });
  it('honours operand display scales (dscale 18 columns)', () => {
    expect(selectDivScale(d('300.000000000000000000'), d('2'))).toBe(18);
    expect(formatDec(pgAvg(d('300.000000000000000000'), 2))).toBe('150.000000000000000000');
    expect(formatDec(pgAvg(d('3'), 2))).toBe('1.5000000000000000');
  });
  it('fails on division by zero', () => {
    expect(() => pgDiv(d('1'), d('0.00'))).toThrow(/division by zero/);
  });
});

describe('pgNumeric rounding and typmod', () => {
  it('rounds half away from zero', () => {
    expect(formatDec(roundDec(d('2.345'), 2))).toBe('2.35');
    expect(formatDec(roundDec(d('-2.345'), 2))).toBe('-2.35');
    expect(formatDec(roundDec(d('2.344'), 2))).toBe('2.34');
    expect(formatDec(roundDec(d('2.3'), 4))).toBe('2.3000');
  });
  it('::numeric(38,18) raises numeric field overflow instead of truncating', () => {
    expect(formatDec(castNumeric(d('99999999999999999999.9999999999999999994'), 38, 18))).toBe('99999999999999999999.999999999999999999');
    expect(() => castNumeric(d('99999999999999999999.9999999999999999995'), 38, 18)).toThrow(/numeric field overflow/);
    expect(() => castNumeric(d('100000000000000000000'), 38, 18)).toThrow(/numeric field overflow/);
  });
});

describe('econ_simulatePolicy math (#85)', () => {
  it('matches PostgreSQL ($1 * ($2/100) * ($3/$4))::numeric(38,18)', () => {
    const r = simulateSimpleInterest('1000000.00', '7.5', 30, 365);
    // PostgreSQL rounds 30/365 to 20 digits before multiplying, hence ...616500
    expect(r.interest).toBe('6164.383561643835616500');
    expect(r.projected).toBe('1006164.383561643835616500');
  });
  it('terminating inputs are exact', () => {
    const r = simulateSimpleInterest('1000', '5', 360, 360);
    expect(r.interest).toBe('50.000000000000000000');
    expect(r.projected).toBe('1050.000000000000000000');
  });
  it('zero days yields zero interest', () => {
    expect(simulateSimpleInterest('123.45', '9.99', 0, 365).interest).toBe('0.000000000000000000');
  });
  it('overflows fail closed rather than truncating', () => {
    expect(() => simulateSimpleInterest('99999999999999999999999999999', '10', 365, 365)).toThrow(/numeric field overflow/);
  });
});

describe('econ_optimizeCapital math (#86)', () => {
  it('splits exactly and gives the remainder to the largest (first on ties) bucket', () => {
    const out = allocateProportional('1000.00', [{ name: 'a', weight: '1' }, { name: 'b', weight: '1' }, { name: 'c', weight: '1' }], 2);
    expect(out).toEqual([{ name: 'a', allocation: '333.34' }, { name: 'b', allocation: '333.33' }, { name: 'c', allocation: '333.33' }]);
  });
  it('largest weight absorbs the remainder and parts sum exactly to total', () => {
    const out = allocateProportional('100', [{ name: 'x', weight: '1' }, { name: 'y', weight: '2' }], 2);
    expect(out).toEqual([{ name: 'x', allocation: '33.33' }, { name: 'y', allocation: '66.67' }]);
  });
  it('keeps the total display scale on the remainder bucket, as PostgreSQL does', () => {
    const out = allocateProportional('100.005', [{ name: 'a', weight: '1' }, { name: 'b', weight: '1' }], 2);
    expect(out).toEqual([{ name: 'a', allocation: '50.005' }, { name: 'b', allocation: '50.00' }]);
  });
  it('zero weight sum yields NULL allocations (NULLIF semantics)', () => {
    expect(allocateProportional('10', [{ name: 'a', weight: '0' }, { name: 'b', weight: '0.00' }], 2))
      .toEqual([{ name: 'a', allocation: null }, { name: 'b', allocation: null }]);
  });
});

describe('econ_analyzeLiquidity / econ_reasonCorridor math (#84, #81)', () => {
  it('mean-delta extrapolation over DECIMAL(38,18) text', () => {
    expect(liquidityProjection('100.000000000000000000', '130.000000000000000000', 4))
      .toEqual({ meanDelta: '10.000000000000000000', projection: '140.000000000000000000' });
    expect(liquidityProjection('0.000000000000000000', '1.000000000000000000', 4))
      .toEqual({ meanDelta: '0.33333333333333333333', projection: '1.33333333333333333333' });
    expect(() => liquidityProjection('1', '2', 1)).toThrow(/n >= 2/);
  });
  it('AVG derived exactly from SUM/COUNT; NULL when empty', () => {
    expect(averageText('10.000000000000000000', 3)).toBe('3.333333333333333333');
    expect(averageText(null, 0)).toBeNull();
  });
  it('corridor dimension keeps the original row shape', () => {
    expect(corridorDimension({ signal_type: 'fx', n: '2', sum_v: '37.000000000000000000', latest: '18.250000000000000000' }))
      .toEqual({ signal_type: 'fx', n: '2', mean: '18.500000000000000000', latest: '18.250000000000000000' });
  });
});
