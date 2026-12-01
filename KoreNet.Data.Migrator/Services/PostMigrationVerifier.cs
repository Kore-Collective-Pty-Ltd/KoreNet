using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace KoreNet.Data.Migrator.Services;

public class PostMigrationVerifier
{
    private readonly string _sqlCs;
    private readonly ILogger<PostMigrationVerifier> _logger;

    public PostMigrationVerifier(string sqlCs, ILogger<PostMigrationVerifier> logger)
    {
        _sqlCs = sqlCs;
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
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);

            await using var checkCmd = new SqlCommand(@"
                SELECT COUNT(*)
                FROM sys.foreign_keys
                WHERE is_disabled = 0", conn);

            var fkCount = Convert.ToInt32(await checkCmd.ExecuteScalarAsync(ct));
            _logger.LogInformation("Foreign key constraints found: {Count}", fkCount);

            // Re-trust and validate any foreign keys left untrusted or unchecked
            // by bulk-load operations (the SQL Server analogue of VALIDATE CONSTRAINT).
            await using var untrusted = new SqlCommand(@"
                SELECT SCHEMA_NAME(t.schema_id) + '.' + t.name AS table_name, fk.name AS constraint_name
                FROM sys.foreign_keys fk
                JOIN sys.tables t ON t.object_id = fk.parent_object_id
                WHERE fk.is_not_trusted = 1 AND fk.is_disabled = 0", conn);
            var pending = new List<(string Table, string Constraint)>();
            await using (var reader = await untrusted.ExecuteReaderAsync(ct))
            {
                while (await reader.ReadAsync(ct))
                    pending.Add((reader.GetString(0), reader.GetString(1)));
            }

            foreach (var (table, constraint) in pending)
            {
                var parts = table.Split('.');
                var qualified = PreFlightValidator.QuoteIdentifier(parts[0]) + "." + PreFlightValidator.QuoteIdentifier(parts[1]);
                await using var validateCmd = new SqlCommand(
                    $"ALTER TABLE {qualified} WITH CHECK CHECK CONSTRAINT {PreFlightValidator.QuoteIdentifier(constraint)}", conn);
                validateCmd.CommandTimeout = 300;
                await validateCmd.ExecuteNonQueryAsync(ct);
            }

            _logger.LogInformation("Foreign key validation: PASSED ({Count} re-validated)", pending.Count);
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
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);

            await using var cmd = new SqlCommand(@"
                SELECT TABLE_SCHEMA, TABLE_NAME
                FROM INFORMATION_SCHEMA.TABLES
                WHERE TABLE_SCHEMA NOT IN ('sys', 'INFORMATION_SCHEMA')
                  AND TABLE_TYPE = 'BASE TABLE'
                ORDER BY TABLE_SCHEMA, TABLE_NAME", conn);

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
                    var qualifiedTable = PreFlightValidator.QuoteIdentifier(schema) + "." + PreFlightValidator.QuoteIdentifier(table);
                    await using var selectCmd = new SqlCommand($"SELECT COUNT(*) FROM {qualifiedTable}", conn);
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
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);

            await using var createCmd = new SqlCommand(@"
                CREATE TABLE #_migration_write_test (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    test_value NVARCHAR(400) NOT NULL,
                    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
                )", conn);
            await createCmd.ExecuteNonQueryAsync(ct);

            var expectedValue = $"write_test_{DateTime.UtcNow:O}";
            await using var insertCmd = new SqlCommand(
                "INSERT INTO #_migration_write_test (test_value) OUTPUT INSERTED.id VALUES (@val)", conn);
            insertCmd.Parameters.AddWithValue("val", expectedValue);
            var insertedId = await insertCmd.ExecuteScalarAsync(ct);

            await using var selectCmd = new SqlCommand(
                "SELECT test_value FROM #_migration_write_test WHERE id = @id", conn);
            selectCmd.Parameters.AddWithValue("id", insertedId!);
            var readBack = await selectCmd.ExecuteScalarAsync(ct);

            await using var deleteCmd = new SqlCommand(
                "DELETE FROM #_migration_write_test WHERE id = @id", conn);
            deleteCmd.Parameters.AddWithValue("id", insertedId!);
            await deleteCmd.ExecuteNonQueryAsync(ct);

            await using var dropCmd = new SqlCommand("DROP TABLE #_migration_write_test", conn);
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
            await using var conn = new SqlConnection(_sqlCs);
            await conn.OpenAsync(ct);

            await using var createCmd = new SqlCommand(@"
                CREATE TABLE #_migration_tx_test (
                    id INT IDENTITY(1,1) PRIMARY KEY,
                    value INT NOT NULL
                )", conn);
            await createCmd.ExecuteNonQueryAsync(ct);

            await using var tx = (SqlTransaction)await conn.BeginTransactionAsync(ct);

            await using var insert1 = new SqlCommand(
                "INSERT INTO #_migration_tx_test (value) VALUES (1)", conn, tx);
            await insert1.ExecuteNonQueryAsync(ct);

            await using var insert2 = new SqlCommand(
                "INSERT INTO #_migration_tx_test (value) VALUES (2)", conn, tx);
            await insert2.ExecuteNonQueryAsync(ct);

            await tx.CommitAsync(ct);

            await using var countCmd = new SqlCommand(
                "SELECT COUNT(*) FROM #_migration_tx_test", conn);
            var count = Convert.ToInt32(await countCmd.ExecuteScalarAsync(ct));

            await using var rollbackTx = (SqlTransaction)await conn.BeginTransactionAsync(ct);
            await using var insert3 = new SqlCommand(
                "INSERT INTO #_migration_tx_test (value) VALUES (3)", conn, rollbackTx);
            await insert3.ExecuteNonQueryAsync(ct);
            await rollbackTx.RollbackAsync(ct);

            await using var countAfter = new SqlCommand(
                "SELECT COUNT(*) FROM #_migration_tx_test", conn);
            var countAfterRollback = Convert.ToInt32(await countAfter.ExecuteScalarAsync(ct));

            var passed = count == 2 && countAfterRollback == 2;

            await using var dropCmd = new SqlCommand("DROP TABLE #_migration_tx_test", conn);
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
