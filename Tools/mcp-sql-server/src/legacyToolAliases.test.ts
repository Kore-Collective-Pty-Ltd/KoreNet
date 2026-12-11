import { describe, expect, it, jest } from '@jest/globals';
import { buildLegacyAliasArgs, LEGACY_POSTGRES_TOOL_ALIASES, legacyAliasesFor } from './legacyToolAliases';

describe('legacy postgres tool aliases', () => {
  it('maps exactly the four read-only sql.* tools to their retired postgres names', () => {
    expect(Object.keys(LEGACY_POSTGRES_TOOL_ALIASES).sort()).toEqual(
      ['sql.describeTable', 'sql.listSchemas', 'sql.listTables', 'sql.query'],
    );
    expect(legacyAliasesFor('sql.query')).toEqual(['postgres.query', 'postgres_query']);
    expect(legacyAliasesFor('sql.listSchemas')).toEqual(['postgres.listSchemas', 'postgres_listSchemas']);
    expect(legacyAliasesFor('sql.listTables')).toEqual(['postgres.listTables', 'postgres_listTables']);
    expect(legacyAliasesFor('sql.describeTable')).toEqual(['postgres.describeTable', 'postgres_describeTable']);
  });

  it('does not alias unknown or future tools (no implicit widening)', () => {
    expect(legacyAliasesFor('sql.execute')).toEqual([]);
    expect(legacyAliasesFor('sql_query')).toEqual([]);
    expect(legacyAliasesFor('toString')).toEqual([]);
    expect(legacyAliasesFor('__proto__')).toEqual([]);
  });

  it('is immutable', () => {
    expect(Object.isFrozen(LEGACY_POSTGRES_TOOL_ALIASES)).toBe(true);
    expect(Object.isFrozen(LEGACY_POSTGRES_TOOL_ALIASES['sql.query'])).toBe(true);
  });

  it('keeps the schema, documents the alias and delegates to the canonical handler', async () => {
    const schema = { sql: 'zod-schema-placeholder' };
    const handler = jest.fn(async (args: unknown) => ({ ok: true, args }));
    const onInvoke = jest.fn();
    const out = buildLegacyAliasArgs('postgres.query', 'sql.query', ['Run a read-only query.', schema, handler], onInvoke);

    expect(out).toHaveLength(3);
    expect(out[0]).toMatch(/^\[Read-only compatibility alias for sql\.query;.*Azure SQL.*\] Run a read-only query\.$/);
    expect(out[1]).toBe(schema);

    const args = { sql: 'SELECT 1' };
    const extra = { signal: undefined };
    const result = await (out[2] as (...a: unknown[]) => Promise<unknown>)(args, extra);
    expect(result).toEqual({ ok: true, args });
    expect(handler).toHaveBeenCalledWith(args, extra);
    expect(onInvoke).toHaveBeenCalledWith('postgres.query', 'sql.query', args);
  });

  it('never lets a failing usage hook block the read path', async () => {
    const handler = jest.fn(async () => 'rows');
    const out = buildLegacyAliasArgs('postgres_listTables', 'sql.listTables', ['d', {}, handler], () => {
      throw new Error('telemetry down');
    });
    await expect((out[2] as () => Promise<unknown>)()).resolves.toBe('rows');
  });

  it('propagates handler errors unchanged (fail-closed)', async () => {
    const out = buildLegacyAliasArgs('postgres.query', 'sql.query', ['d', {}, async () => { throw new Error('Only SELECT/WITH allowed'); }], () => undefined);
    await expect((out[2] as () => Promise<unknown>)()).rejects.toThrow('Only SELECT/WITH allowed');
  });
});
