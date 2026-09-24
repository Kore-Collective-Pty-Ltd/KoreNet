/**
 * Exact fixed-point arithmetic for the Simulation engine. Uses scaled BigInt
 * (default 18 fractional digits) so scenario math is deterministic and never
 * uses IEEE-754 floating point (KoreNet money-math rule). All operations are
 * pure functions; this module has no I/O and is unit-tested in isolation.
 */

export const DEFAULT_SCALE = 18;

export type Op = 'set' | 'add' | 'sub' | 'mul' | 'div' | 'min' | 'max' | 'clamp';
export const OPS: readonly Op[] = ['set', 'add', 'sub', 'mul', 'div', 'min', 'max', 'clamp'];

const DECIMAL = /^-?\d{1,29}(\.\d{1,30})?$/;

export class FixedPoint {
  readonly scaleFactor: bigint;

  constructor(readonly scale: number = DEFAULT_SCALE) {
    if (!Number.isInteger(scale) || scale < 0 || scale > 30) {
      throw new Error(`scale must be an integer in [0,30], got ${scale}`);
    }
    this.scaleFactor = 10n ** BigInt(scale);
  }

  /** Parse an exact decimal string into a scaled BigInt. Rejects float notation. */
  parse(value: string): bigint {
    if (typeof value !== 'string' || !DECIMAL.test(value)) {
      throw new Error(`invalid decimal '${value}' (no float/exponent notation; max 29 int digits)`);
    }
    const neg = value.startsWith('-');
    const unsigned = neg ? value.slice(1) : value;
    const [intPart, fracPartRaw = ''] = unsigned.split('.');
    const frac = (fracPartRaw + '0'.repeat(this.scale)).slice(0, this.scale);
    const scaled = BigInt(intPart) * this.scaleFactor + BigInt(frac || '0');
    return neg ? -scaled : scaled;
  }

  /** Format a scaled BigInt back to a canonical decimal string. */
  format(scaled: bigint): string {
    const neg = scaled < 0n;
    const abs = neg ? -scaled : scaled;
    const intPart = abs / this.scaleFactor;
    const fracPart = abs % this.scaleFactor;
    let out = intPart.toString();
    if (this.scale > 0) {
      const frac = fracPart.toString().padStart(this.scale, '0').replace(/0+$/, '');
      if (frac.length > 0) out += `.${frac}`;
    }
    return neg && (intPart !== 0n || fracPart !== 0n) ? `-${out}` : out;
  }

  add(a: bigint, b: bigint): bigint {
    return a + b;
  }
  sub(a: bigint, b: bigint): bigint {
    return a - b;
  }
  /** (a*b)/scale — exact product at fixed scale (truncated toward zero). */
  mul(a: bigint, b: bigint): bigint {
    return (a * b) / this.scaleFactor;
  }
  /** (a*scale)/b — exact quotient at fixed scale (truncated toward zero). Guards div-by-zero. */
  div(a: bigint, b: bigint): bigint {
    if (b === 0n) throw new Error('division by zero');
    return (a * this.scaleFactor) / b;
  }
  min(a: bigint, b: bigint): bigint {
    return a < b ? a : b;
  }
  max(a: bigint, b: bigint): bigint {
    return a > b ? a : b;
  }
  clamp(v: bigint, lo: bigint, hi: bigint): bigint {
    if (lo > hi) throw new Error('clamp lo must be <= hi');
    return this.max(this.min(v, hi), lo);
  }
}

export interface Step {
  op: Op;
  var: string;
  value?: string; // required for set/add/sub/mul/div
  lo?: string; // required for clamp
  hi?: string; // required for clamp
}

export interface TraceEntry {
  step: number;
  op: Op;
  var: string;
  before: string;
  after: string;
}

const VAR_NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;

/**
 * Run a scenario deterministically. Returns the final state (var -> decimal
 * string) and a per-step trace. Pure — no side effects.
 */
export function runScenario(
  initialState: Record<string, string>,
  steps: Step[],
  scale: number = DEFAULT_SCALE,
): { finalState: Record<string, string>; trace: TraceEntry[] } {
  const fp = new FixedPoint(scale);
  const state = new Map<string, bigint>();
  for (const [k, v] of Object.entries(initialState)) {
    if (!VAR_NAME.test(k)) throw new Error(`invalid variable name '${k}'`);
    state.set(k, fp.parse(v));
  }

  const trace: TraceEntry[] = [];
  steps.forEach((step, i) => {
    if (!VAR_NAME.test(step.var)) throw new Error(`step ${i}: invalid variable name '${step.var}'`);
    if (!OPS.includes(step.op)) throw new Error(`step ${i}: unsupported op '${step.op}'`);
    const before = state.get(step.var) ?? 0n;
    let after: bigint;
    switch (step.op) {
      case 'set':
        after = fp.parse(requireValue(step, i));
        break;
      case 'add':
        after = fp.add(before, fp.parse(requireValue(step, i)));
        break;
      case 'sub':
        after = fp.sub(before, fp.parse(requireValue(step, i)));
        break;
      case 'mul':
        after = fp.mul(before, fp.parse(requireValue(step, i)));
        break;
      case 'div':
        after = fp.div(before, fp.parse(requireValue(step, i)));
        break;
      case 'min':
        after = fp.min(before, fp.parse(requireValue(step, i)));
        break;
      case 'max':
        after = fp.max(before, fp.parse(requireValue(step, i)));
        break;
      case 'clamp': {
        if (step.lo === undefined || step.hi === undefined) throw new Error(`step ${i}: clamp requires lo and hi`);
        after = fp.clamp(before, fp.parse(step.lo), fp.parse(step.hi));
        break;
      }
      default:
        throw new Error(`step ${i}: unsupported op`);
    }
    state.set(step.var, after);
    trace.push({ step: i, op: step.op, var: step.var, before: fp.format(before), after: fp.format(after) });
  });

  const finalState: Record<string, string> = {};
  for (const [k, v] of state) finalState[k] = fp.format(v);
  return { finalState, trace };
}

function requireValue(step: Step, i: number): string {
  if (step.value === undefined) throw new Error(`step ${i}: op '${step.op}' requires 'value'`);
  return step.value;
}

/** Compare two final states, returning per-variable exact deltas (b - a). */
export function diffStates(a: Record<string, string>, b: Record<string, string>, scale: number = DEFAULT_SCALE): Record<string, { a: string; b: string; delta: string }> {
  const fp = new FixedPoint(scale);
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  const out: Record<string, { a: string; b: string; delta: string }> = {};
  for (const k of [...keys].sort()) {
    const av = a[k] ?? '0';
    const bv = b[k] ?? '0';
    out[k] = { a: av, b: bv, delta: fp.format(fp.sub(fp.parse(bv), fp.parse(av))) };
  }
  return out;
}
