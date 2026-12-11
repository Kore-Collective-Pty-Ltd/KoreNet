/**
 * Exact decimal arithmetic reproducing PostgreSQL `numeric` semantics
 * (scaled BigInt — NEVER IEEE-754 floating point).
 *
 * Why in-process: SQL Server DECIMAL arithmetic derives result types that, for
 * DECIMAL(38,18) operands, collapse the scale of `*` and `/` to 6 digits
 * (see "Precision, scale, and length (Transact-SQL)"). The Economic Brain
 * outputs were defined by PostgreSQL `numeric`, so the exact PG rules are
 * reproduced here and the database only stores DECIMAL(38,18) values and
 * computes exact SUM/MIN/MAX/COUNT, returned as NVARCHAR strings.
 *
 * Reproduced PostgreSQL rules (src/backend/utils/adt/numeric.c):
 *   - `+` / `-`: exact, dscale = max(dscale1, dscale2)
 *   - `*`: exact, dscale = dscale1 + dscale2
 *   - `/` and AVG(): select_div_scale() then round half away from zero
 *   - round(x, s) and ::numeric(p,s): round half away from zero to s;
 *     ::numeric(p,s) raises "numeric field overflow" if |x| >= 10^(p-s)
 *   - text output prints exactly dscale fractional digits.
 */

export interface Dec {
  /** unscaled integer value */
  readonly u: bigint;
  /** display scale (number of fractional digits), as PostgreSQL dscale */
  readonly s: number;
}

const DEC_TEXT = /^(-)?(\d+)(?:\.(\d+))?$/;
const NUMERIC_MIN_SIG_DIGITS = 16;
const DEC_DIGITS = 4;
const NUMERIC_MAX_DISPLAY_SCALE = 1000;

const pow10 = (n: number): bigint => 10n ** BigInt(n);
const abs = (v: bigint): bigint => (v < 0n ? -v : v);
const sign = (v: bigint): bigint => (v < 0n ? -1n : v > 0n ? 1n : 0n);

/** Parse an exact decimal string; dscale = number of fractional digits as written. */
export function parseDec(text: string): Dec {
  const m = DEC_TEXT.exec(text);
  if (!m) throw new Error(`invalid exact decimal '${text}' (fail-closed; no float/exponent notation)`);
  const frac = m[3] ?? '';
  const u = BigInt(`${m[2]}${frac}`);
  return { u: m[1] ? -u : u, s: frac.length };
}

export function decFromInt(n: number | bigint): Dec {
  if (typeof n === 'number' && !Number.isSafeInteger(n)) throw new Error(`not a safe integer: ${n}`);
  return { u: BigInt(n), s: 0 };
}

/** PostgreSQL numeric_out: exactly `s` fractional digits, no exponent, no '-0'. */
export function formatDec(d: Dec): string {
  const neg = d.u < 0n;
  let digits = abs(d.u).toString();
  if (d.s > 0) {
    digits = digits.padStart(d.s + 1, '0');
    digits = `${digits.slice(0, digits.length - d.s)}.${digits.slice(digits.length - d.s)}`;
  }
  return neg && d.u !== 0n ? `-${digits}` : digits;
}

/** Canonicalise a decimal string read from SQL (NVARCHAR cast of DECIMAL). */
export function canonical(text: string | null | undefined): string | null {
  return text === null || text === undefined ? null : formatDec(parseDec(text));
}

export function compareDec(a: Dec, b: Dec): number {
  const s = Math.max(a.s, b.s);
  const x = a.u * pow10(s - a.s);
  const y = b.u * pow10(s - b.s);
  return x < y ? -1 : x > y ? 1 : 0;
}

export function addDec(a: Dec, b: Dec): Dec {
  const s = Math.max(a.s, b.s);
  return { u: a.u * pow10(s - a.s) + b.u * pow10(s - b.s), s };
}

export function subDec(a: Dec, b: Dec): Dec {
  return addDec(a, { u: -b.u, s: b.s });
}

export function mulDec(a: Dec, b: Dec): Dec {
  return { u: a.u * b.u, s: a.s + b.s };
}

/** round(x, s): half away from zero; result dscale = s (s >= 0). */
export function roundDec(d: Dec, s: number): Dec {
  if (!Number.isInteger(s) || s < 0) throw new Error(`invalid rounding scale ${s}`);
  if (s >= d.s) return { u: d.u * pow10(s - d.s), s };
  const f = pow10(d.s - s);
  let q = d.u / f; // truncates toward zero
  const r = d.u % f;
  if (abs(r) * 2n >= f) q += sign(d.u);
  return { u: q, s };
}

/** Exact quotient a/b rounded half away from zero to `rscale` digits. */
export function divRound(a: Dec, b: Dec, rscale: number): Dec {
  if (b.u === 0n) throw new Error('division by zero');
  const num = a.u * pow10(b.s + rscale);
  const den = b.u * pow10(a.s);
  let q = num / den;
  const r = num % den;
  if (abs(r) * 2n >= abs(den)) q += sign(num) * sign(den);
  return { u: q, s: rscale };
}

/** NBASE=10000 weight and first (most significant) digit, as PostgreSQL stores them. */
function pgWeightAndFirstDigit(d: Dec): { weight: number; first: bigint } {
  if (d.u === 0n) return { weight: 0, first: 0n };
  const a = abs(d.u);
  const exp10 = a.toString().length - 1 - d.s; // decimal exponent of the leading digit
  const weight = Math.floor(exp10 / DEC_DIGITS);
  const shift = d.s + DEC_DIGITS * weight;
  const first = shift >= 0 ? a / pow10(shift) : a * pow10(-shift);
  return { weight, first };
}

/** PostgreSQL select_div_scale(). */
export function selectDivScale(a: Dec, b: Dec): number {
  const x = pgWeightAndFirstDigit(a);
  const y = pgWeightAndFirstDigit(b);
  let qweight = x.weight - y.weight;
  if (x.first <= y.first) qweight -= 1;
  let rscale = NUMERIC_MIN_SIG_DIGITS - qweight * DEC_DIGITS;
  rscale = Math.max(rscale, a.s, b.s, 0);
  return Math.min(rscale, NUMERIC_MAX_DISPLAY_SCALE);
}

/** PostgreSQL numeric `/` operator. */
export function pgDiv(a: Dec, b: Dec): Dec {
  return divRound(a, b, selectDivScale(a, b));
}

/** PostgreSQL AVG(numeric) = SUM / COUNT via numeric division. */
export function pgAvg(sum: Dec, count: number | bigint): Dec {
  return pgDiv(sum, decFromInt(count));
}

/** PostgreSQL `::numeric(precision, scale)` (rounds; overflow is an error, never truncation). */
export function castNumeric(d: Dec, precision: number, scale: number): Dec {
  const r = roundDec(d, scale);
  if (abs(r.u) >= pow10(precision)) {
    throw new Error(`numeric field overflow: a field with precision ${precision}, scale ${scale} must round to an absolute value less than 10^${precision - scale}`);
  }
  return r;
}
