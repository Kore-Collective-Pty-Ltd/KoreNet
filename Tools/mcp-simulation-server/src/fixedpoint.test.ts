import { FixedPoint, runScenario, diffStates } from './fixedpoint';

describe('FixedPoint parse/format', () => {
  const fp = new FixedPoint(18);
  it('round-trips exact decimals', () => {
    for (const v of ['0', '1', '1.5', '1000000.000001', '-42.25', '0.000000000000000001']) {
      expect(fp.format(fp.parse(v))).toBe(v);
    }
  });
  it('normalizes trailing zeros and -0', () => {
    expect(fp.format(fp.parse('1.2300'))).toBe('1.23');
    expect(fp.format(fp.parse('-0'))).toBe('0');
  });
  it('rejects float/exponent notation', () => {
    expect(() => fp.parse('1e3')).toThrow(/invalid decimal/);
    expect(() => fp.parse('NaN')).toThrow(/invalid decimal/);
    expect(() => fp.parse('1.2.3')).toThrow(/invalid decimal/);
  });
});

describe('FixedPoint arithmetic (exact)', () => {
  const fp = new FixedPoint(18);
  const P = (s: string) => fp.parse(s);
  it('add/sub/mul/div are exact at scale', () => {
    expect(fp.format(fp.add(P('0.1'), P('0.2')))).toBe('0.3'); // the classic float trap
    expect(fp.format(fp.mul(P('1.5'), P('2')))).toBe('3');
    expect(fp.format(fp.div(P('1'), P('4')))).toBe('0.25');
  });
  it('div truncates toward zero at scale, never floats', () => {
    // 1/3 at 18dp
    expect(fp.format(fp.div(P('1'), P('3')))).toBe('0.333333333333333333');
  });
  it('guards division by zero', () => {
    expect(() => fp.div(P('1'), P('0'))).toThrow(/division by zero/);
  });
  it('clamp bounds correctly and validates lo<=hi', () => {
    expect(fp.format(fp.clamp(P('5'), P('0'), P('3')))).toBe('3');
    expect(fp.format(fp.clamp(P('-1'), P('0'), P('3')))).toBe('0');
    expect(() => fp.clamp(P('1'), P('3'), P('0'))).toThrow(/lo must be <= hi/);
  });
});

describe('runScenario', () => {
  it('applies steps deterministically with a full trace', () => {
    const { finalState, trace } = runScenario(
      { balance: '100', rate: '0' },
      [
        { op: 'set', var: 'rate', value: '0.05' },
        { op: 'mul', var: 'balance', value: '1.1' },
        { op: 'add', var: 'balance', value: '5' },
        { op: 'clamp', var: 'balance', lo: '0', hi: '120' },
      ],
    );
    expect(finalState).toEqual({ balance: '115', rate: '0.05' });
    expect(trace).toHaveLength(4);
    expect(trace[3]).toMatchObject({ op: 'clamp', var: 'balance', before: '115', after: '115' });
  });

  it('is reproducible (same inputs -> same outputs)', () => {
    const scenario = { s: { x: '2' }, steps: [{ op: 'mul' as const, var: 'x', value: '3' }] };
    const r1 = runScenario(scenario.s, scenario.steps);
    const r2 = runScenario(scenario.s, scenario.steps);
    expect(r1).toEqual(r2);
    expect(r1.finalState.x).toBe('6');
  });

  it('rejects invalid variable names and unknown ops', () => {
    expect(() => runScenario({ 'bad name': '1' }, [])).toThrow(/invalid variable name/);
    // @ts-expect-error deliberately invalid op for the guard test
    expect(() => runScenario({ x: '1' }, [{ op: 'pow', var: 'x', value: '2' }])).toThrow(/unsupported op/);
  });

  it('requires value for arithmetic ops and lo/hi for clamp', () => {
    expect(() => runScenario({ x: '1' }, [{ op: 'add', var: 'x' }])).toThrow(/requires 'value'/);
    expect(() => runScenario({ x: '1' }, [{ op: 'clamp', var: 'x' }])).toThrow(/clamp requires lo and hi/);
  });
});

describe('diffStates', () => {
  it('computes exact per-variable deltas', () => {
    const d = diffStates({ a: '10', b: '5' }, { a: '12.5', c: '1' });
    expect(d.a).toEqual({ a: '10', b: '12.5', delta: '2.5' });
    expect(d.b).toEqual({ a: '5', b: '0', delta: '-5' });
    expect(d.c).toEqual({ a: '0', b: '1', delta: '1' });
  });
});
