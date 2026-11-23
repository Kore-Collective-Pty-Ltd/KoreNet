import { retainPcfFailureDiagnostic, sanitizedPcfSchemaDiagnostic } from './runbookDiagnostic';

describe('PCF failure diagnostic retention', () => {
  test('retains only bounded metadata under the original tenant and correlation', async () => {
    const putArtifact = jest.fn().mockResolvedValue('artifact-hash');
    const result = await retainPcfFailureDiagnostic({ putArtifact }, 'tenant', 'correlation', {
      status: 'FAILED', exitCode: 1,
      stdoutTail: JSON.stringify({ errorType: 'OperationalError', reason: 'secret-value',
        accessToken: 'secret-token', connectionString: 'secret-connection' }),
    });
    expect(result).toBe('artifact-hash');
    expect(putArtifact).toHaveBeenCalledTimes(1);
    const [tenant, correlation, name, content] = putArtifact.mock.calls[0];
    expect([tenant, correlation, name]).toEqual([
      'tenant', 'correlation', 'pcf-schema.failure-diagnostic.json',
    ]);
    expect(JSON.parse(content.toString('utf8'))).toEqual({
      status: 'FAILED', exitCode: 1, errorType: 'OperationalError',
    });
    expect(content.toString('utf8')).not.toContain('secret');
  });

  test.each(['truncated-json', 'null', '[]', '42', '{"errorType":"secret-value"}'])(
    'retains an unavailable marker without copying untrusted output: %s', async (stdoutTail) => {
      const putArtifact = jest.fn().mockResolvedValue('artifact-hash');
      await retainPcfFailureDiagnostic({ putArtifact }, 'tenant', 'correlation', {
        status: 'secret-status', exitCode: null, stdoutTail,
      });
      expect(JSON.parse(putArtifact.mock.calls[0][3].toString('utf8'))).toEqual({
        status: 'UNKNOWN', exitCode: null, errorType: 'diagnostic-unavailable',
      });
    },
  );

  test('propagates persistence failure instead of claiming evidence was retained', async () => {
    const putArtifact = jest.fn().mockRejectedValue(new Error('artifact unavailable'));
    await expect(retainPcfFailureDiagnostic({ putArtifact }, 'tenant', 'correlation', {
      status: 'FAILED', exitCode: 1, stdoutTail: '{"errorType":"ValidationError"}',
    })).rejects.toThrow('artifact unavailable');
  });
});

describe('PCF safe outcome logging', () => {
  const correlationId = 'f0a13261-3d93-42f8-8c40-b32fe9f7eb98';
  const payload = {
    runbookId: 'RB-PCF-STATE-SCHEMA-PREPARE-001', correlationId,
    status: 'FAILED', errorType: 'OperationalError', sqlState: 'HYT00',
    reason: 'Password=synthetic-secret', password: 'synthetic-secret', accessToken: 'synthetic-token',
  };

  test('keeps only safe failure metadata', () => {
    const result = sanitizedPcfSchemaDiagnostic(JSON.stringify(payload), correlationId);
    expect(result).toMatchObject({ diagnosticStatus: 'AVAILABLE', scriptStatus: 'FAILED', errorType: 'OperationalError', sqlState: 'HYT00' });
    expect(JSON.stringify(result)).not.toMatch(/synthetic-secret|synthetic-token|Password=/);
  });

  test.each(['{malformed', JSON.stringify({ ...payload, correlationId: 'other' }),
    JSON.stringify({ ...payload, runbookId: 'other' }), JSON.stringify({ ...payload, status: 'other' })])(
    'rejects unusable or mismatched output without echoing it: %s', (output) => {
      expect(sanitizedPcfSchemaDiagnostic(output, correlationId)).toEqual({ diagnosticStatus: 'UNAVAILABLE' });
    },
  );

  test('maps known validation reasons to fixed codes', () => {
    const result = sanitizedPcfSchemaDiagnostic(JSON.stringify({ ...payload, errorType: 'ValidationError', reason: 'PCF schema preparation permissions are missing' }), correlationId);
    expect(result.reasonCode).toBe('SQL_SCHEMA_PERMISSIONS_MISSING');
  });

  test('retains validated SQLSTATE metadata without untrusted exception text', async () => {
    const putArtifact = jest.fn().mockResolvedValue('artifact-hash');
    await retainPcfFailureDiagnostic({ putArtifact }, 'tenant', correlationId, {
      status: 'FAILED', exitCode: 1, stdoutTail: JSON.stringify(payload),
    });
    const stored = JSON.parse(putArtifact.mock.calls[0][3].toString('utf8'));
    expect(stored.diagnostic).toMatchObject({ scriptStatus: 'FAILED', sqlState: 'HYT00' });
    expect(JSON.stringify(stored)).not.toMatch(/synthetic-secret|synthetic-token|Password=/);
  });

  test('does not log arbitrary exception names or invalid SQLSTATEs', () => {
    const result = sanitizedPcfSchemaDiagnostic(JSON.stringify({ ...payload, errorType: 'synthetic-secret', sqlState: 'synthetic-token' }), correlationId);
    expect(result.errorType).toBe('UNCLASSIFIED');
    expect(result.sqlState).toBeUndefined();
    expect(JSON.stringify(result)).not.toMatch(/synthetic-secret|synthetic-token/);
  });

  test('preserves dry-run mode without asserting a schema apply', () => {
    const result = sanitizedPcfSchemaDiagnostic(JSON.stringify({ ...payload, status: 'COMPLETED', mode: 'DRY_RUN', schemaPrepared: false }), correlationId);
    expect(result).toMatchObject({ scriptStatus: 'COMPLETED', mode: 'DRY_RUN', schemaPrepared: false });
  });
});