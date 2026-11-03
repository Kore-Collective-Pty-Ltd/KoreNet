using Common.Fabric.Configuration;
using Npgsql;

namespace KoreOps.Module.Services;

public static class KoreOpsPostgres
{
    public static string Resolve(IConfiguration configuration)
    {
        var raw = configuration["KORENET_PG_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(raw)) raw = configuration["POSTGRES_CONNECTION_STRING"];
        if (string.IsNullOrWhiteSpace(raw))
            throw new InvalidOperationException("KoreOps requires an Azure PostgreSQL connection string.");

        NpgsqlConnectionStringBuilder connection;
        try { connection = new NpgsqlConnectionStringBuilder(raw); }
        catch (ArgumentException)
        {
            throw new InvalidOperationException("KoreOps requires Npgsql connection-string syntax; MSSQL is not supported.");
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