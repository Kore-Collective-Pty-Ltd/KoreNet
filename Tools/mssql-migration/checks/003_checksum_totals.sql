-- =====================================================================
-- 003_checksum_totals.sql — Whole-table checksum totals
-- KoreNet PostgreSQL -> MSSQL migration validation library.
--
-- Emits one engine-native aggregate checksum per table.
--
-- IMPORTANT: Postgres md5 and MSSQL BINARY_CHECKSUM are DIFFERENT
-- algorithms — do NOT compare the two scalars against each other. Use
-- these fragments for same-engine before/after snapshots (freeze vs
-- post-cutover drift, re-run stability). Cross-engine equality is
-- validated by the runner's canonical Python checksum instead.
--
-- Placeholders: {schema}.{table}; {pk_list} is reserved for ordering
-- hints in variant queries.
-- =====================================================================

-- >>> mssql
-- CHECKSUM_AGG aggregates per-row BINARY_CHECKSUM values and is
-- insensitive to row order. Caveat: BINARY_CHECKSUM ignores
-- text/ntext/xml/image and trailing detail in some (n)varchar(max)
-- values — always pair with 001_rowcount_parity.
SELECT CHECKSUM_AGG(BINARY_CHECKSUM(*)) AS table_checksum
FROM {schema}.{table};
-- >>> end

-- >>> postgres
-- Order-insensitive md5 total: each row's text form is md5-hashed, the
-- first 8 bytes are reinterpreted as a bigint, and the values are
-- summed. Row text form depends on column order and cast rules, so keep
-- source DDL column order aligned with the target for comparability.
SELECT COALESCE(SUM(('x' || substr(row_md5, 1, 16))::bit(64)::bigint), 0)
       AS table_checksum
FROM (
    SELECT md5(t::text) AS row_md5
    FROM {schema}.{table} AS t
) AS s;
-- >>> end
