using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
using Npgsql;

namespace KoreNet.Teams.Services;

public static class TeamsApprovalDatabaseTarget
{
    public static void Validate(string connectionString, string? expectedDatabase, string? provider = null)
    {
        if (string.IsNullOrWhiteSpace(expectedDatabase))
            throw new InvalidOperationException("An explicitly approved Teams database name is required");

        if (KoreDb.IsSqlServer(provider))
        {
            SqlConnectionStringBuilder sql;
            try { sql = new SqlConnectionStringBuilder(connectionString); }
            catch (ArgumentException) { throw new InvalidOperationException("Invalid Teams database configuration; contents withheld"); }
            var database = string.IsNullOrWhiteSpace(sql.InitialCatalog) ? sql["Database"] as string : sql.InitialCatalog;
            if (!string.Equals(database, expectedDatabase, StringComparison.Ordinal))
                throw new InvalidOperationException("Teams database does not match the approved migration target");
            if (string.IsNullOrWhiteSpace(sql.DataSource) || !sql.Encrypt || sql.TrustServerCertificate)
                throw new InvalidOperationException("Teams persistence requires an explicit host and fully verified TLS");
            return;
        }

        NpgsqlConnectionStringBuilder connection;
        try { connection = new NpgsqlConnectionStringBuilder(connectionString); }
        catch (ArgumentException) { throw new InvalidOperationException("Invalid Teams database configuration; contents withheld"); }
        if (!string.Equals(connection.Database, expectedDatabase, StringComparison.Ordinal))
            throw new InvalidOperationException("Teams database does not match the approved migration target");
        if (string.IsNullOrWhiteSpace(connection.Host) || connection.SslMode != SslMode.VerifyFull
            || connection.TrustServerCertificate)
            throw new InvalidOperationException("Teams persistence requires an explicit host and fully verified TLS");
    }
}
