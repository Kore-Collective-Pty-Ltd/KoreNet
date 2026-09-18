using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.Data.Migrator.Services;

public class PostMigrationVerifier
{
    private readonly string _pgCs;
    private readonly ILogger<PostMigrationVerifier> _logger;

    public PostMigrationVerifier(string pgCs, ILogger<PostMigrationVerifier> logger)
    {
        _pgCs = pgCs;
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
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);

            await using var cmd = new NpgsqlCommand("SET session_replication_role = 'origin'", conn);
            await cmd.ExecuteNonQueryAsync(ct);

            await using var checkCmd = new NpgsqlCommand(@"
                SELECT COUNT(*)
                FROM information_schema.table_constraints
                WHERE constraint_type = 'FOREIGN KEY'", conn);

            var fkCount = Convert.ToInt32(await checkCmd.ExecuteScalarAsync(ct));
            _logger.LogInformation("Foreign key constraints found: {Count}", fkCount);

            await using var validateCmd = new NpgsqlCommand(@"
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
                END $$;", conn);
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
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);

            await using var cmd = new NpgsqlCommand(@"
                SELECT table_schema, table_name
                FROM information_schema.tables
                WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
                                    AND table_type = 'BASE TABLE'
                                ORDER BY table_schema, table_name", conn);

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            int tablesRead = 0;

            var tables = new List<(string Schema, string Table)>();
            while (await reader.ReadAsync(ct))
            {
                tables.Add((reader.GetString(0), reader.GetString(1)));
                tablesRead++;
            }
            await reader.CloseAsync();

            foreach (var (schema, table) in tables)
            {
                try
                {
                    using var identifiers = new NpgsqlCommandBuilder();
                    var qualifiedTable = identifiers.QuoteIdentifier(schema) + "." + identifiers.QuoteIdentifier(table);
                    await using var selectCmd = new NpgsqlCommand($"SELECT COUNT(*) FROM {qualifiedTable}", conn);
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
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);

            await using var createCmd = new NpgsqlCommand(@"
                CREATE TEMP TABLE _migration_write_test (
                    id SERIAL PRIMARY KEY,
                    test_value TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )", conn);
            await createCmd.ExecuteNonQueryAsync(ct);

            var expectedValue = $"write_test_{DateTime.UtcNow:O}";
            await using var insertCmd = new NpgsqlCommand(
                "INSERT INTO _migration_write_test (test_value) VALUES (@val) RETURNING id", conn);
            insertCmd.Parameters.AddWithValue("val", expectedValue);
            var insertedId = await insertCmd.ExecuteScalarAsync(ct);

            await using var selectCmd = new NpgsqlCommand(
                "SELECT test_value FROM _migration_write_test WHERE id = @id", conn);
            selectCmd.Parameters.AddWithValue("id", insertedId!);
            var readBack = await selectCmd.ExecuteScalarAsync(ct);

            await using var deleteCmd = new NpgsqlCommand(
                "DELETE FROM _migration_write_test WHERE id = @id", conn);
            deleteCmd.Parameters.AddWithValue("id", insertedId!);
            await deleteCmd.ExecuteNonQueryAsync(ct);

            await using var dropCmd = new NpgsqlCommand("DROP TABLE pg_temp._migration_write_test", conn);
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
            await using var conn = new NpgsqlConnection(_pgCs);
            await conn.OpenAsync(ct);

            await using var createCmd = new NpgsqlCommand(@"
                CREATE TEMP TABLE _migration_tx_test (
                    id SERIAL PRIMARY KEY,
                    value INT NOT NULL
                )", conn);
            await createCmd.ExecuteNonQueryAsync(ct);

            await using var tx = await conn.BeginTransactionAsync(ct);

            await using var insert1 = new NpgsqlCommand(
                "INSERT INTO _migration_tx_test (value) VALUES (1)", conn, tx);
            await insert1.ExecuteNonQueryAsync(ct);

            await using var insert2 = new NpgsqlCommand(
                "INSERT INTO _migration_tx_test (value) VALUES (2)", conn, tx);
            await insert2.ExecuteNonQueryAsync(ct);

            await tx.CommitAsync(ct);

            await using var countCmd = new NpgsqlCommand(
                "SELECT COUNT(*) FROM _migration_tx_test", conn);
            var count = Convert.ToInt32(await countCmd.ExecuteScalarAsync(ct));

            await using var rollbackTx = await conn.BeginTransactionAsync(ct);
            await using var insert3 = new NpgsqlCommand(
                "INSERT INTO _migration_tx_test (value) VALUES (3)", conn, rollbackTx);
            await insert3.ExecuteNonQueryAsync(ct);
            await rollbackTx.RollbackAsync(ct);

            await using var countAfter = new NpgsqlCommand(
                "SELECT COUNT(*) FROM _migration_tx_test", conn);
            var countAfterRollback = Convert.ToInt32(await countAfter.ExecuteScalarAsync(ct));

            var passed = count == 2 && countAfterRollback == 2;

            await using var dropCmd = new NpgsqlCommand("DROP TABLE pg_temp._migration_tx_test", conn);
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
