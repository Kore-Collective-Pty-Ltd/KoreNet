/**
 * pgvector -> Azure SQL VECTOR helpers.
 *
 * Embeddings are passed to Azure SQL as a JSON array string bound to an
 * NVARCHAR parameter and cast with `CAST(@p AS VECTOR(n))`; distances use
 * `VECTOR_DISTANCE(<metric>, a, b)`. The metric names map 1:1 onto the pgvector
 * operators the servers used before the port:
 *   cosine -> '<=>' -> VECTOR_DISTANCE('cosine', ...)
 *   l2     -> '<->' -> VECTOR_DISTANCE('euclidean', ...)
 *   ip     -> '<#>' -> VECTOR_DISTANCE('dot', ...)   (negative inner product in both)
 */

/** Azure SQL VECTOR(float32) supports at most 1998 dimensions. */
export const MAX_VECTOR_DIMENSIONS = 1998;

const METRIC_FUNCTIONS: Record<string, string> = {
  cosine: 'cosine',
  l2: 'euclidean',
  ip: 'dot',
};

export const VECTOR_METRICS = Object.keys(METRIC_FUNCTIONS);

/** Resolve the VECTOR_DISTANCE metric literal for a tool-level metric name. */
export function vectorDistanceMetric(metric: string): string {
  const fn = METRIC_FUNCTIONS[metric];
  if (!fn) throw new Error(`Unsupported metric '${metric}'. Use one of: ${VECTOR_METRICS.join(', ')}`);
  return fn;
}

/**
 * Serialize a numeric embedding into the JSON array text Azure SQL casts to
 * VECTOR(n), validating every element is finite (no NaN/Infinity/injection).
 */
export function toVectorJson(embedding: number[], label = 'embedding'): string {
  if (!Array.isArray(embedding) || embedding.length === 0) throw new Error(`${label} must be a non-empty array of numbers`);
  if (embedding.length > MAX_VECTOR_DIMENSIONS) {
    throw new Error(`${label} has ${embedding.length} dimensions; Azure SQL VECTOR supports at most ${MAX_VECTOR_DIMENSIONS}`);
  }
  for (const n of embedding) {
    if (typeof n !== 'number' || !Number.isFinite(n)) throw new Error(`${label} must contain only finite numbers`);
  }
  return `[${embedding.join(',')}]`;
}

/**
 * Build `VECTOR_DISTANCE('<metric>', CAST(<column> AS VECTOR(n)), CAST(@<param> AS VECTOR(n)))`.
 * `columnSql` must be an already-validated, bracket-quoted identifier; `dims`
 * is the validated query-embedding length. Casting the stored column is a no-op
 * for a VECTOR(n) column and converts a JSON-array NVARCHAR column; a stored
 * vector of a different dimension fails the query (as pgvector did).
 */
export function vectorDistanceSql(metric: string, columnSql: string, paramName: string, dims: number): string {
  if (!Number.isInteger(dims) || dims < 1 || dims > MAX_VECTOR_DIMENSIONS) {
    throw new Error(`vector dimension must be an integer from 1 to ${MAX_VECTOR_DIMENSIONS}`);
  }
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(paramName)) throw new Error(`Invalid SQL parameter name '${paramName}'`);
  const fn = vectorDistanceMetric(metric);
  return `VECTOR_DISTANCE('${fn}', CAST(${columnSql} AS VECTOR(${dims})), CAST(@${paramName} AS VECTOR(${dims})))`;
}

const IDENTIFIER = /^[A-Za-z_][A-Za-z0-9_]*$/;

/** Validate a SQL identifier (schema/table/column) before bracket-quoting it. */
export function assertIdentifier(kind: string, value: string): string {
  if (!IDENTIFIER.test(value)) throw new Error(`Invalid ${kind} identifier '${value}': must match ${IDENTIFIER.source}`);
  if (value.length > 128) throw new Error(`Invalid ${kind} identifier: exceeds 128 chars`);
  return value;
}

/** Bracket-quote a validated identifier. */
export function quoteIdent(kind: string, value: string): string {
  return `[${assertIdentifier(kind, value)}]`;
}
