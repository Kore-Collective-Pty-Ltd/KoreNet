using System.Data.Common;
using Microsoft.Data.SqlClient;
namespace KoreAudit.Infrastructure;

/// <summary>
/// SQL Server connection source for the standalone KoreAudit service.
/// Azure SQL (KoreNetProd) is the only supported provider (PD-1 MSSQL-only
/// owner decision); any configured provider value other than
/// sqlserver/mssql/azuresql fails closed.
/// </summary>
internal static class EcoDb
{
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
                    "[EcoDb] Unsupported database provider '" + p + "'. Only sqlserver, mssql or azuresql are supported.")
            };
        }
    }

    public static DbConnection Create(string connectionString) =>
        new SqlConnection(connectionString);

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
