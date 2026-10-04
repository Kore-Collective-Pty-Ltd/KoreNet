using Common.Fabric.Configuration;
using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
using Npgsql;

namespace KoreOps.Module.Services;

public static class KoreOpsPostgres
{
    public static string Resolve(IConfiguration configuration)
    {
        if (KoreDb.IsSqlServer(KoreDb.Provider(configuration)))
            return ResolveSqlServer(configuration);
        return ResolvePostgres(configuration);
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

    private static string ResolvePostgres(IConfiguration configuration)
    {
        var raw = configuration["KORENET_PG_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(raw)) raw = configuration["POSTGRES_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(raw))
            throw new InvalidOperationException("KoreOps requires an Azure PostgreSQL connection string.");

        NpgsqlConnectionStringBuilder connection;
        try { connection = new NpgsqlConnectionStringBuilder(raw); }
        catch (ArgumentException)
        {
            throw new InvalidOperationException("KoreOps requires Npgsql connection-string syntax; MSSQL is not supported for this target.");
        }

        if (string.IsNullOrWhiteSpace(connection.Host)
            || connection.Host.Contains(',')
            || !connection.Host.EndsWith(PostgresManagedServicePolicy.ManagedHostSuffix, StringComparison.OrdinalIgnoreCase)
            || string.IsNullOrWhiteSpace(connection.Database))
            throw new InvalidOperationException("KoreOps requires a named database on Azure Database for PostgreSQL.");

        connection.SslMode = SslMode.VerifyFull;
        connection.Timeout = 5;
        connection.CommandTimeout = 5;
        connection.Options = "-c default_transaction_read_only=on";
        connection.IncludeErrorDetail = false;
        return connection.ConnectionString;
    }
}
