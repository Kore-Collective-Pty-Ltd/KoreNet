using KoreNet.Common.Persistence;

namespace KoreOps.Module.Services;

public static class KoreOpsPostgres
{
    /// <summary>
    /// Resolves the SQL Server (Azure SQL) connection string for KoreOps lookups.
    /// Fails closed when no managed SQL connection string is configured.
    /// </summary>
    public static string Resolve(IConfiguration configuration)
    {
        return KoreDb.ResolveConnectionString(configuration, "KoreOpsDb")
            ?? throw new InvalidOperationException(
                "KoreOps requires a SQL Server connection string (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb).");
    }
}
