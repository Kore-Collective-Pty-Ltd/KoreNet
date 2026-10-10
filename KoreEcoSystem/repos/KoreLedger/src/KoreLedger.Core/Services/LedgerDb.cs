using System.Data.Common;
using Microsoft.Data.SqlClient;
using Npgsql;

namespace KoreLedger.Core.Services;

/// <summary>
/// Provider-neutral connection source for KoreLedger.
/// SqlServer is the production default (WO-2026-1005); the PostgreSQL arm is
/// retained for the transitional window via KORENET_DB_PROVIDER/DB_PROVIDER.
/// </summary>
public sealed class LedgerDb
{
    private readonly string _connectionString;
    private readonly NpgsqlDataSource? _pgDataSource;

    public LedgerDb(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        if (!IsSqlServer)
        {
            _pgDataSource = new NpgsqlDataSourceBuilder(connectionString).Build();
        }
    }

    public static bool IsSqlServer
    {
        get
        {
            // Mirrors KoreDb.Provider env precedence; invalid values fail closed.
            var p = (Environment.GetEnvironmentVariable("KORENET_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("KORE_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("FABRIC_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("DB_PROVIDER")
                ?? "sqlserver").Trim().ToLowerInvariant();
            return p switch
            {
                "sqlserver" or "mssql" or "azuresql" => true,
                "postgres" or "postgresql" or "npgsql" => false,
                _ => throw new InvalidOperationException(
                    "[LedgerDb] Unsupported database provider '" + p + "'. Configure sqlserver, mssql or azuresql; " +
                    "PostgreSQL requires an explicit legacy/rollback selection.")
            };
        }
    }

    public bool IsSql => IsSqlServer;

    public async Task<DbConnection> OpenConnectionAsync(CancellationToken ct = default)
    {
        if (IsSqlServer)
        {
            var connection = new SqlConnection(_connectionString);
            try
            {
                await connection.OpenAsync(ct);
                return connection;
            }
            catch
            {
                await connection.DisposeAsync();
                throw;
            }
        }
        return await _pgDataSource!.OpenConnectionAsync(ct);
    }
}

internal static class LedgerDbCommandExtensions
{
    public static DbParameter AddParam(this DbCommand command, string name, object? value)
    {
        var parameter = command.CreateParameter();
        parameter.ParameterName = name.StartsWith('@') || name.StartsWith(':') || name.StartsWith('?')
            ? name
            : "@" + name;
        parameter.Value = value ?? DBNull.Value;
        command.Parameters.Add(parameter);
        return parameter;
    }
}
