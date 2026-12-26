using Microsoft.Data.SqlClient;

namespace KoreNet.Teams.Services;

public static class TeamsApprovalDatabaseTarget
{
    /// <summary>
    /// Detects a SqlClient-format connection string (Azure SQL / MSSQL). Postgres
    /// is no longer a valid target — anything that is not SqlClient format fails
    /// closed rather than being routed to a provider that is not configured.
    /// </summary>
    public static bool IsSqlServerFormat(string connectionString)
        => connectionString.Contains("Initial Catalog", StringComparison.OrdinalIgnoreCase)
            || connectionString.Contains("Persist Security Info", StringComparison.OrdinalIgnoreCase)
            || connectionString.Contains("TrustServerCertificate", StringComparison.OrdinalIgnoreCase)
            || connectionString.StartsWith("Server=tcp:", StringComparison.OrdinalIgnoreCase);

    public static void Validate(string connectionString, string? expectedDatabase)
    {
        if (string.IsNullOrWhiteSpace(expectedDatabase))
            throw new InvalidOperationException("An explicitly approved Teams database name is required");
        if (!IsSqlServerFormat(connectionString))
            throw new InvalidOperationException("Teams persistence requires a SqlClient-format (Azure SQL / SQL Server) connection string");
        ValidateSqlServer(connectionString, expectedDatabase);
    }

    private static void ValidateSqlServer(string connectionString, string expectedDatabase)
    {
        SqlConnectionStringBuilder connection;
        try { connection = new SqlConnectionStringBuilder(connectionString); }
        catch (ArgumentException) { throw new InvalidOperationException("Invalid Teams database configuration; contents withheld"); }
        if (!string.Equals(connection.InitialCatalog, expectedDatabase, StringComparison.Ordinal))
            throw new InvalidOperationException("Teams database does not match the approved migration target");
        if (string.IsNullOrWhiteSpace(connection.DataSource) || !connection.Encrypt || connection.TrustServerCertificate)
            throw new InvalidOperationException("Teams persistence requires an explicit server and verified encrypted transport");
    }
}
