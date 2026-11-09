using System.Data.Common;
using Microsoft.Data.SqlClient;
namespace KoreLedger.Core.Services;

/// <summary>
/// SQL Server connection source for KoreLedger.
/// Azure SQL (KoreNetProd) is the only supported provider (PD-1 MSSQL-only
/// owner decision); any configured provider value other than
/// sqlserver/mssql/azuresql fails closed.
/// </summary>
public sealed class LedgerDb
{
    private readonly string _connectionString;

    public LedgerDb(string connectionString)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _ = IsSqlServer;
    }

    public static bool IsSqlServer
    {
        get
        {
            var p = (Environment.GetEnvironmentVariable("KORENET_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("KORE_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("FABRIC_DB_PROVIDER")
                ?? Environment.GetEnvironmentVariable("DB_PROVIDER")
                ?? "sqlserver").Trim().ToLowerInvariant();
            return p switch
            {
                "sqlserver" or "mssql" or "azuresql" => true,
                _ => throw new InvalidOperationException(
                    "[LedgerDb] Unsupported database provider '" + p + "'. Only sqlserver, mssql or azuresql are supported.")
            };
        }
    }

    public bool IsSql => IsSqlServer;

    public async Task<DbConnection> OpenConnectionAsync(CancellationToken ct = default)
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
