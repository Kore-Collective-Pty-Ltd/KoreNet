namespace KoreNet.Persistence.Postgres;

public sealed class PostgresOptions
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
