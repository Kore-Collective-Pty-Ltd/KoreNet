using Common.Fabric.Configuration;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
namespace KoreOps.Module.Services;

public static class KoreOpsDb
{
    public static string Resolve(IConfiguration configuration)
        => ResolveSqlServer(configuration);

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
