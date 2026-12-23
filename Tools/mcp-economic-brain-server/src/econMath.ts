/**
 * Economic Brain shadow-mode computations, reproducing the original
 * PostgreSQL `numeric` expressions exactly (see pgNumeric.ts). Pure functions:
 * no I/O, no execution, no floating point on monetary values.
 */
import {
  addDec, canonical, castNumeric, compareDec, decFromInt, formatDec, mulDec, parseDec, pgAvg, pgDiv, roundDec, subDec,
} from './pgNumeric.js';
import type { Dec } from './pgNumeric.js';

/** Exact AVG(value)::text from an exact SUM(value) and COUNT(*); null when there are no rows. */
export function averageText(sumText: string | null | undefined, count: number): string | null {
  if (count <= 0 || sumText === null || sumText === undefined) return null;
  return formatDec(pgAvg(parseDec(sumText), count));
}

/**
 * Liquidity mean-delta extrapolation (#84):
 *   mean_delta = (last - first) / (n - 1)
 *   projection = last + (last - first) / (n - 1)
 */
export function liquidityProjection(firstText: string, lastText: string, n: number): { meanDelta: string; projection: string } {
  if (!Number.isSafeInteger(n) || n < 2) throw new Error(`liquidity projection needs n >= 2, have ${n}`);
  const first = parseDec(firstText);
  const last = parseDec(lastText);
  const delta = pgDiv(subDec(last, first), decFromInt(n - 1));
  return { meanDelta: formatDec(delta), projection: formatDec(addDec(last, delta)) };
}

/**
 * Simple-interest policy simulation (#85), as PostgreSQL evaluated
 *   ($1 * ($2 / 100) * ($3 / $4))::numeric(38,18)          -> interest
 *   ($1 + $1 * ($2 / 100) * ($3 / $4))::numeric(38,18)     -> projected
 */
export function simulateSimpleInterest(principalText: string, ratePctText: string, days: number, basis: number): { interest: string; projected: string } {
  const principal = parseDec(principalText);
  const rate = parseDec(ratePctText);
  const ratio = pgDiv(decFromInt(days), decFromInt(basis));
  const interestRaw = mulDec(mulDec(principal, pgDiv(rate, decFromInt(100))), ratio);
  return {
    interest: formatDec(castNumeric(interestRaw, 38, 18)),
    projected: formatDec(castNumeric(addDec(principal, interestRaw), 38, 18)),
  };
}

/**
 * Proportional allocation with remainder-to-largest (#86), as PostgreSQL evaluated
 *   alloc_i    = round(total * w_i / NULLIF(SUM(w), 0), scale)
 *   remainder  = total - SUM(alloc)
 *   allocation = alloc + remainder for the bucket ranked first by (weight DESC, idx ASC)
 * A zero weight sum yields NULL allocations (NULLIF semantics), as in PostgreSQL.
 */
export function allocateProportional(totalText: string, buckets: readonly { name: string; weight: string }[], scale: number): { name: string; allocation: string | null }[] {
  const total = parseDec(totalText);
  const weights = buckets.map((b) => parseDec(b.weight));
  const wsum = weights.reduce<Dec>((acc, w) => addDec(acc, w), { u: 0n, s: 0 });
  if (wsum.u === 0n) return buckets.map((b) => ({ name: b.name, allocation: null }));
  const allocs = weights.map((w) => roundDec(pgDiv(mulDec(total, w), wsum), scale));
  const allocSum = allocs.reduce<Dec>((acc, a) => addDec(acc, a), { u: 0n, s: scale });
  const remainder = subDec(total, allocSum);
  let largest = 0;
  for (let i = 1; i < weights.length; i += 1) {
    if (compareDec(weights[i]!, weights[largest]!) > 0) largest = i; // ties keep the lowest idx
  }
  return buckets.map((b, i) => ({
    name: b.name,
    allocation: formatDec(i === largest ? addDec(allocs[i]!, remainder) : allocs[i]!),
  }));
}

/** Corridor-reasoning dimension row in the original output shape. */
export function corridorDimension(row: { signal_type: string; n: string; sum_v: string | null; latest: string | null }): { signal_type: string; n: string; mean: string | null; latest: string | null } {
  const n = parseInt(row.n, 10);
  return { signal_type: row.signal_type, n: row.n, mean: averageText(row.sum_v, n), latest: canonical(row.latest) };
}
