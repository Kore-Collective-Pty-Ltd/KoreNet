using Microsoft.Extensions.Logging;
using Npgsql;

namespace KORS.GoLive.Module.Services;

internal static class PostgreSqlHealthProbe
{
    internal static async Task<(bool IsHealthy, string Status, string? ErrorMessage)> CheckAsync(
        string? connectionString, ILogger logger, CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (string.IsNullOrWhiteSpace(connectionString))
            return (false, "NOT_CONFIGURED", "KORENET_PG_CONNECTION_STRING is required for PostgreSQL health verification.");

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(TimeSpan.FromSeconds(15));
        try
        {
            var settings = new NpgsqlConnectionStringBuilder(connectionString);
            if (string.IsNullOrWhiteSpace(settings.Host) || string.IsNullOrWhiteSpace(settings.Database))
                return (false, "INVALID_CONFIGURATION", "An explicit PostgreSQL host and database are required.");
            await using var connection = new NpgsqlConnection(settings.ConnectionString);
            await connection.OpenAsync(deadline.Token);
            await using var transaction = await connection.BeginTransactionAsync(deadline.Token);
            await using var readOnly = new NpgsqlCommand("SET TRANSACTION READ ONLY", connection, transaction);
            await readOnly.ExecuteNonQueryAsync(deadline.Token);
            await using var command = new NpgsqlCommand("SELECT 1", connection, transaction) { CommandTimeout = 10 };
            var healthy = await command.ExecuteScalarAsync(deadline.Token) is int value && value == 1;
            await transaction.RollbackAsync(deadline.Token);
            return healthy ? (true, "HEALTHY", null)
                : (false, "QUERY_FAILED", "PostgreSQL health query returned an unexpected result.");
        }
        catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch (Exception error)
        {
            logger.LogError("PostgreSQL health verification failed ({ErrorType})", error.GetType().Name);
            return (false, deadline.IsCancellationRequested ? "TIMEOUT" : "UNREACHABLE",
                "PostgreSQL read-only health verification failed; review connection configuration and availability.");
        }
    }
}