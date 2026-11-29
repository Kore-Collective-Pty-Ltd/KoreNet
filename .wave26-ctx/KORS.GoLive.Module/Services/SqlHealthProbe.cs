using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;

namespace KORS.GoLive.Module.Services;

internal static class SqlHealthProbe
{
    internal static async Task<(bool IsHealthy, string Status, string? ErrorMessage)> CheckAsync(
        string? connectionString, ILogger logger, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (string.IsNullOrWhiteSpace(connectionString))
            return (false, "NOT_CONFIGURED", "KORENET_SQL_CONNECTION_STRING (or ConnectionStrings:FabricSqlDb) is required for database health verification.");

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        try
        {
            // Fail closed on malformed connstrings before opening a socket.
            var parsed = new Microsoft.Data.SqlClient.SqlConnectionStringBuilder(connectionString);
            if (string.IsNullOrWhiteSpace(parsed.DataSource) || string.IsNullOrWhiteSpace(parsed.InitialCatalog))
                return (false, "INVALID_CONFIGURATION", "An explicit SqlServer host (Server/Data Source) and database (Initial Catalog/Database) are required.");
            await using var connection = KoreDb.CreateResolved(connectionString);
            await connection.OpenAsync(deadline.Token);
            // The rolled-back transaction guarantees read-only posture on SqlServer.
            await using var transaction = await connection.BeginTransactionAsync(deadline.Token);
            await using var command = connection.CreateCommand();
            command.Transaction = transaction;
            command.CommandText = "SELECT 1";
            command.CommandTimeout = 10;
            var healthy = await command.ExecuteScalarAsync(deadline.Token) is int value && value == 1;
            await transaction.RollbackAsync(deadline.Token);
            return healthy ? (true, "HEALTHY", null)
                : (false, "QUERY_FAILED", "Database health query returned an unexpected result.");
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception error)
        {
            logger.LogError("Database health verification failed ({ErrorType})", error.GetType().Name);
            return (false, deadline.IsCancellationRequested ? "TIMEOUT" : "UNREACHABLE",
                "Database read-only health verification failed; review connection configuration and availability.");
        }
    }
}
