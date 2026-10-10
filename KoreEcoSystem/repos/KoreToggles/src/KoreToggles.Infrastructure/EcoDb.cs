using System.Data.Common;
using Microsoft.Data.SqlClient;
using Npgsql;

namespace KoreToggles.Infrastructure;

/// <summary>
/// Minimal provider selection for the standalone KoreToggles service.
/// SqlServer is the production default (WO-2026-1005); the PostgreSQL arm is
/// retained for the transitional window via KORENET_DB_PROVIDER/DB_PROVIDER.
/// </summary>
internal static class EcoDb
{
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
                    "[EcoDb] Unsupported database provider '" + p + "'. Configure sqlserver, mssql or azuresql; " +
                    "PostgreSQL requires an explicit legacy/rollback selection.")
            };
        }
    }

    public static DbConnection Create(string connectionString) =>
        IsSqlServer ? new SqlConnection(connectionString) : new NpgsqlConnection(connectionString);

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
