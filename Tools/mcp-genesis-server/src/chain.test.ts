import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { anchorContentHash, GENESIS_SEED, sha256 } from './chain';

const MIGRATION = join(__dirname, '..', '..', '..', 'db', 'azure-sql', '158_genesis.sql');

describe('genesis hash chain (byte-identical with the PostgreSQL formula)', () => {
  it('hashes UTF-8 bytes of height|type|subject|payload|prev', () => {
    const expected = sha256('7|knowledge|mem:42|aa|bb');
    expect(anchorContentHash(7n, 'knowledge', 'mem:42', 'aa', 'bb')).toBe(expected);
    expect(anchorContentHash(7, 'knowledge', 'mem:42', 'aa', 'bb')).toBe(expected);
  });

  it('BIGINT heights returned by mssql as strings hash identically via BigInt()', () => {
    const fromDb = '9007199254740993'; // > Number.MAX_SAFE_INTEGER
    expect(anchorContentHash(BigInt(fromDb), 'decision', 's', 'p', 'q')).toBe(sha256(`${fromDb}|decision|s|p|q`));
  });

  it('pins the canonical Genesis Block 07 seed', () => {
    expect(GENESIS_SEED.payloadHash).toBe('a156c9cfd2cf8874f8dc1624913f419fd96460dd465b9e6c38549dab9cfbff67');
    expect(GENESIS_SEED.prevHash).toBe('e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
    expect(GENESIS_SEED.contentHash).toBe(
      sha256(`0|genesis|GENESIS_BLOCK_07|${GENESIS_SEED.payloadHash}|${GENESIS_SEED.prevHash}`),
    );
  });

  it('the T-SQL migration seeds exactly the server-computed block-0 hashes', () => {
    const ddl = readFileSync(MIGRATION, 'utf8');
    expect(ddl).toContain(`@payload_hash VARCHAR(64) = '${GENESIS_SEED.payloadHash}'`);
    expect(ddl).toContain(`@prev_hash    VARCHAR(64) = '${GENESIS_SEED.prevHash}'`);
    expect(ddl).toContain(`@content_hash VARCHAR(64) = '${GENESIS_SEED.contentHash}'`);
  });

  it('the T-SQL migration enforces append-only with INSTEAD OF UPDATE, DELETE triggers that THROW', () => {
    const ddl = readFileSync(MIGRATION, 'utf8');
    for (const table of ['anchors', 'snapshots']) {
      const re = new RegExp(
        `CREATE OR ALTER TRIGGER genesis_block\\.trg_${table}_append_only\\s+ON genesis_block\\.${table}\\s+INSTEAD OF UPDATE, DELETE\\s+AS\\s+BEGIN[\\s\\S]*?THROW`,
      );
      expect(ddl).toMatch(re);
    }
    expect(ddl).not.toMatch(/\b(jsonb|timestamptz|gen_random_uuid|pgcrypto|digest\()/i);
  });
});
