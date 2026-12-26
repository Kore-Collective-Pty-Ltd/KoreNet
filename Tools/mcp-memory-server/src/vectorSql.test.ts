import { MAX_VECTOR_DIMENSIONS, assertIdentifier, quoteIdent, toVectorJson, vectorDistanceMetric, vectorDistanceSql } from './vectorSql';

describe('vectorSql', () => {
  it('maps pgvector metrics onto VECTOR_DISTANCE metrics', () => {
    expect(vectorDistanceMetric('cosine')).toBe('cosine');
    expect(vectorDistanceMetric('l2')).toBe('euclidean');
    expect(vectorDistanceMetric('ip')).toBe('dot');
    expect(() => vectorDistanceMetric('hamming')).toThrow('Unsupported metric');
  });

  it('serializes embeddings as JSON array text and validates finiteness', () => {
    expect(toVectorJson([0.1, -0.2, 0])).toBe('[0.1,-0.2,0]');
    expect(JSON.parse(toVectorJson([1, 2, 3]))).toEqual([1, 2, 3]);
    expect(() => toVectorJson([])).toThrow('non-empty');
    expect(() => toVectorJson([1, Number.NaN])).toThrow('finite');
    expect(() => toVectorJson([1, Number.POSITIVE_INFINITY], 'queryEmbedding')).toThrow('queryEmbedding must contain only finite numbers');
    expect(() => toVectorJson(new Array(MAX_VECTOR_DIMENSIONS + 1).fill(0))).toThrow('at most 1998');
  });

  it('builds a VECTOR_DISTANCE expression with the query dimension', () => {
    expect(vectorDistanceSql('cosine', '[embedding]', 'q', 1536)).toBe(
      "VECTOR_DISTANCE('cosine', CAST([embedding] AS VECTOR(1536)), CAST(@q AS VECTOR(1536)))",
    );
    expect(vectorDistanceSql('ip', '[e]', 'q', 3)).toContain("VECTOR_DISTANCE('dot'");
    expect(() => vectorDistanceSql('cosine', '[e]', 'q', 0)).toThrow('vector dimension');
    expect(() => vectorDistanceSql('cosine', '[e]', 'q; DROP', 3)).toThrow('Invalid SQL parameter name');
  });

  it('validates and bracket-quotes identifiers', () => {
    expect(assertIdentifier('table', 'vectormesh_embeddings')).toBe('vectormesh_embeddings');
    expect(quoteIdent('schema', 'fabric')).toBe('[fabric]');
    expect(() => assertIdentifier('table', 'x]; DROP TABLE y')).toThrow('Invalid table identifier');
    expect(() => assertIdentifier('table', 'a'.repeat(129))).toThrow('exceeds 128');
  });
});
