using Common.Fabric.Configuration;

namespace KoreOps.Module.Services;

public static class KoreOpsPostgres
{
    /// <summary>
    /// Resolves the managed Azure SQL connection string for KoreOps read-only
    /// lookup-schema probes (was: managed Azure PostgreSQL on korenetprog).
    /// Targets the consolidated fabric.* schema on Azure SQL Database.
    /// </summary>
    public static string Resolve(IConfiguration configuration)
    {
        var raw =
            configuration.GetConnectionString("FabricSqlDb") ??
            configuration.GetConnectionString("KoreNetSqlDb") ??
            configuration.GetConnectionString("SqlServer") ??
            configuration["KORENET_SQL_CONNECTION_STRING"] ??
            configuration["FABRIC_SQL_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(raw))
            throw new InvalidOperationException("KoreOps requires a managed Azure SQL connection string.");

        return SqlManagedServicePolicy.ValidateOrNull(raw)
            ?? throw new InvalidOperationException("KoreOps requires a named database on Azure SQL Database (*.database.windows.net).");
    }
}
