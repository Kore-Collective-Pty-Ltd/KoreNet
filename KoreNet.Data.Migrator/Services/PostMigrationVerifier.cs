using System.Data.Common;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class PostMigrationVerifier
{
    private readonly string _cs;
    private readonly bool _isSql;
    private readonly ILogger<PostMigrationVerifier> _logger;

    public PostMigrationVerifier(string connectionString, ILogger<PostMigrationVerifier> logger)
    {
        _cs = connectionString;
        _isSql = KoreDb.IsSqlServer(KoreDb.Provider());
        _logger = logger;
    }

    public async Task<PostVerificationResult> VerifyAsync(CancellationToken ct = default)
    {
        var result = new PostVerificationResult();

        result.ForeignKeysValid = await VerifyForeignKeysAsync(ct);
        result.ReadTestPassed = await VerifyReadOperationsAsync(ct);
        result.WriteTestPassed = await VerifyWriteOperationsAsync(ct);
        result.TransactionTestPassed = await VerifyTransactionsAsync(ct);

        result.Passed = result.ForeignKeysValid
            && result.ReadTestPassed
            && result.WriteTestPassed
            && result.TransactionTestPassed;

        _logger.LogInformation("Post-migration verification: {Status} (FK={FK}, Read={Read}, Write={Write}, Tx={Tx})",
            result.Passed ? "PASSED" : "FAILED",
            result.ForeignKeysValid, result.ReadTestPassed, result.WriteTestPassed, result.TransactionTestPassed);

        return result;
    }

    private async Task<bool> VerifyForeignKeysAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);

            if (!_isSql)
            {
                await using var replicaCmd = conn.CreateCommand();
                replicaCmd.CommandText = "SET session_replication_role = 'origin'";
                await replicaCmd.ExecuteNonQueryAsync(ct);
            }

            await using var checkCmd = conn.CreateCommand();
            checkCmd.CommandText = @"
                SELECT COUNT(*)
                FROM information_schema.table_constraints
                WHERE constraint_type = 'FOREIGN KEY'";
            var fkCount = Convert.ToInt32(await checkCmd.ExecuteScalarAsync(ct));
            _logger.LogInformation("Foreign key constraints found: {Count}", fkCount);

            await using var validateCmd = conn.CreateCommand();
            // Validate every FK against existing rows. pg iterates pg_constraint
            // with VALIDATE CONSTRAINT; SqlServer re-checks with WITH CHECK CHECK.
            validateCmd.CommandText = _isSql
                ? """
                  DECLARE @sql nvarchar(max) = N'';
                  SELECT @sql = @sql + N'ALTER TABLE ' + QUOTENAME(SCHEMA_NAME(t.schema_id))
                      + N'.' + QUOTENAME(t.name) + N' WITH CHECK CHECK CONSTRAINT '
                      + QUOTENAME(fk.name) + N';'
                  FROM sys.foreign_keys fk
                  JOIN sys.tables t ON t.object_id = fk.parent_object_id;
                  EXEC sp_executesql @sql;
                  """
                : """
                  DO $$
                  DECLARE r RECORD;
                  BEGIN
                      FOR r IN
                          SELECT conname, conrelid::regclass AS table_name
                          FROM pg_constraint
                          WHERE contype = 'f'
                      LOOP
                          EXECUTE format('ALTER TABLE %s VALIDATE CONSTRAINT %I', r.table_name, r.conname);
                      END LOOP;
                  END $$;
                  """;
            validateCmd.CommandTimeout = 300;
            await validateCmd.ExecuteNonQueryAsync(ct);

            _logger.LogInformation("Foreign key validation: PASSED");
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Foreign key validation failed");
            return false;
        }
    }

    private async Task<bool> VerifyReadOperationsAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);

            await using var cmd = conn.CreateCommand();
            var schemaFilter = _isSql
                ? "table_schema NOT IN ('sys', 'INFORMATION_SCHEMA')"
                : "table_schema NOT IN ('pg_catalog', 'information_schema')";
            cmd.CommandText = $@"
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE {schemaFilter}
                    AND table_type = 'BASE TABLE'
                ORDER BY table_schema, table_name";

            int tablesRead = 0;
            var tables = new List<(string Schema, string Table)>();
            await using (var reader = await cmd.ExecuteReaderAsync(ct))
            {
                while (await reader.ReadAsync(ct))
                {
                    tables.Add((reader.GetString(0), reader.GetString(1)));
                    tablesRead++;
                }
            }

            foreach (var (schema, table) in tables)
            {
                try
                {
                    var qualifiedTable = KoreDb.QuoteIdent(schema) + "." + KoreDb.QuoteIdent(table);
                    await using var selectCmd = conn.CreateCommand();
                    selectCmd.CommandText = $"SELECT COUNT(*) FROM {qualifiedTable}";
                    selectCmd.CommandTimeout = 30;
                    await selectCmd.ExecuteScalarAsync(ct);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning("Read test failed for {Schema}.{Table}: {Error}", schema, table, ex.Message);
                    return false;
                }
            }

            var passed = tablesRead > 0;
            _logger.LogInformation("Read operations test: {Status} ({Count} tables)", passed ? "PASSED" : "FAILED_EMPTY_DATABASE", tablesRead);
            return passed;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Read operations test failed");
            return false;
        }
    }

    private async Task<bool> VerifyWriteOperationsAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);

            var (tempName, createSql, dropSql) = _isSql
                ? ("#migration_write_test",
                   "CREATE TABLE #migration_write_test (id int IDENTITY PRIMARY KEY, test_value nvarchar(max) NOT NULL, created_at datetimeoffset NOT NULL DEFAULT SYSUTCDATETIME())",
                   "DROP TABLE #migration_write_test")
                : ("_migration_write_test",
                   "CREATE TEMP TABLE _migration_write_test (id SERIAL PRIMARY KEY, test_value TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())",
                   "DROP TABLE pg_temp._migration_write_test");

            await using var createCmd = conn.CreateCommand();
            createCmd.CommandText = createSql;
            await createCmd.ExecuteNonQueryAsync(ct);

            var expectedValue = $"write_test_{DateTime.UtcNow:O}";
            await using var insertCmd = conn.CreateCommand();
            insertCmd.CommandText = _isSql
                ? $"INSERT INTO {tempName} (test_value) OUTPUT INSERTED.id VALUES (@val)"
                : $"INSERT INTO {tempName} (test_value) VALUES (@val) RETURNING id";
            insertCmd.AddParam("val", expectedValue);
            var insertedId = await insertCmd.ExecuteScalarAsync(ct);

            await using var selectCmd = conn.CreateCommand();
            selectCmd.CommandText = $"SELECT test_value FROM {tempName} WHERE id = @id";
            selectCmd.AddParam("id", insertedId!);
            var readBack = await selectCmd.ExecuteScalarAsync(ct);

            await using var deleteCmd = conn.CreateCommand();
            deleteCmd.CommandText = $"DELETE FROM {tempName} WHERE id = @id";
            deleteCmd.AddParam("id", insertedId!);
            await deleteCmd.ExecuteNonQueryAsync(ct);

            await using var dropCmd = conn.CreateCommand();
            dropCmd.CommandText = dropSql;
            await dropCmd.ExecuteNonQueryAsync(ct);

            var passed = string.Equals(readBack as string, expectedValue, StringComparison.Ordinal);
            _logger.LogInformation("Write operations test: {Status}", passed ? "PASSED" : "FAILED_VALUE_MISMATCH");
            return passed;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Write operations test failed");
            return false;
        }
    }

    private async Task<bool> VerifyTransactionsAsync(CancellationToken ct)
    {
        try
        {
            await using var conn = KoreDb.CreateResolved(_cs);
            await conn.OpenAsync(ct);

            var (tempName, createSql, dropSql) = _isSql
                ? ("#migration_tx_test",
                   "CREATE TABLE #migration_tx_test (id int IDENTITY PRIMARY KEY, value int NOT NULL)",
                   "DROP TABLE #migration_tx_test")
                : ("_migration_tx_test",
                   "CREATE TEMP TABLE _migration_tx_test (id SERIAL PRIMARY KEY, value INT NOT NULL)",
                   "DROP TABLE pg_temp._migration_tx_test");

            await using var createCmd = conn.CreateCommand();
            createCmd.CommandText = createSql;
            await createCmd.ExecuteNonQueryAsync(ct);

            await using var tx = await conn.BeginTransactionAsync(ct);

            await using var insert1 = conn.CreateCommand();
            insert1.Transaction = tx;
            insert1.CommandText = $"INSERT INTO {tempName} (value) VALUES (1)";
            await insert1.ExecuteNonQueryAsync(ct);

            await using var insert2 = conn.CreateCommand();
            insert2.Transaction = tx;
            insert2.CommandText = $"INSERT INTO {tempName} (value) VALUES (2)";
            await insert2.ExecuteNonQueryAsync(ct);

            await tx.CommitAsync(ct);

            await using var countCmd = conn.CreateCommand();
            countCmd.CommandText = $"SELECT COUNT(*) FROM {tempName}";
            var count = Convert.ToInt32(await countCmd.ExecuteScalarAsync(ct));

            await using var rollbackTx = await conn.BeginTransactionAsync(ct);
            await using var insert3 = conn.CreateCommand();
            insert3.Transaction = rollbackTx;
            insert3.CommandText = $"INSERT INTO {tempName} (value) VALUES (3)";
            await insert3.ExecuteNonQueryAsync(ct);
            await rollbackTx.RollbackAsync(ct);

            await using var countAfter = conn.CreateCommand();
            countAfter.CommandText = $"SELECT COUNT(*) FROM {tempName}";
            var countAfterRollback = Convert.ToInt32(await countAfter.ExecuteScalarAsync(ct));

            var passed = count == 2 && countAfterRollback == 2;

            await using var dropCmd = conn.CreateCommand();
            dropCmd.CommandText = dropSql;
            await dropCmd.ExecuteNonQueryAsync(ct);

            _logger.LogInformation("Transaction test: {Status} (commit={Count}, after_rollback={AfterRollback})",
                passed ? "PASSED" : "FAILED", count, countAfterRollback);
            return passed;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Transaction test failed");
            return false;
        }
    }
}
