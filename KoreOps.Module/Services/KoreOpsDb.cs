using Common.Fabric.Configuration;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
namespace KoreOps.Module.Services;

public static class KoreOpsDb
{
    public static string Resolve(IConfiguration configuration)
    {
        // Fail closed on the configured provider before touching any connection string:
        // SQL Server / Azure SQL ("sqlserver", "mssql", "azuresql") is the only supported
        // KoreOps provider. Anything else (e.g. "postgres", "npgsql") is rejected.
        string provider;
        try { provider = KoreDb.Provider(configuration); }
        catch (InvalidOperationException ex)
        {
            throw new InvalidOperationException(
                "KoreOps supports only the SQL Server / Azure SQL provider (sqlserver, mssql, azuresql); "
                + "the configured database provider is not supported.", ex);
        }

        if (!KoreDb.IsSqlServer(provider))
            throw new InvalidOperationException(
                "KoreOps supports only the SQL Server / Azure SQL provider (sqlserver, mssql, azuresql).");

        return ResolveSqlServer(configuration);
    }

    private static string ResolveSqlServer(IConfiguration configuration)
    {
        var raw = KoreDb.ResolveConnectionString(configuration, null, KoreDb.SqlServer);
        if (string.IsNullOrWhiteSpace(raw))
            throw new InvalidOperationException("KoreOps requires an Azure SQL connection string.");

        SqlConnectionStringBuilder connection;
        try { connection = new SqlConnectionStringBuilder(raw); }
        catch (ArgumentException)
        {
            throw new InvalidOperationException("KoreOps requires SqlClient connection-string syntax for Azure SQL.");
        }

        if (string.IsNullOrWhiteSpace(connection.DataSource)
            || connection.DataSource.Contains(',')
            || !connection.DataSource.EndsWith(".database.windows.net", StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(connection.InitialCatalog))
            throw new InvalidOperationException("KoreOps requires a named database on Azure SQL Database.");

        connection.Encrypt = true;
        connection.TrustServerCertificate = false;
        connection.ConnectTimeout = 5;
        connection.CommandTimeout = 5;
        return connection.ConnectionString;
    }
}
