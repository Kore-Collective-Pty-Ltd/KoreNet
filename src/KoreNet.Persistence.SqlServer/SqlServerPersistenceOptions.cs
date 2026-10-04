namespace KoreNet.Persistence.SqlServer;

/// <summary>
/// Options for the MSSQL persistence substrate. Mirrors
/// <c>KoreNet.Persistence.Postgres.PostgresOptions</c> (root copy) for the
/// Microsoft.EntityFrameworkCore.SqlServer provider.
/// </summary>
public sealed class SqlServerPersistenceOptions
{
    public string ConnectionString { get; set; } = string.Empty;
    public string? MigrationsAssembly { get; set; }
    public string? MigrationsHistoryTable { get; set; }
    public string? MigrationsHistorySchema { get; set; }
    public bool EnableTenantEnforcement { get; set; } = true;
    public bool EnableAuditStamping { get; set; } = true;
    public int MaxRetryCount { get; set; } = 5;
    public int MaxRetryDelaySeconds { get; set; } = 30;
    public int CommandTimeoutSeconds { get; set; } = 60;
}
