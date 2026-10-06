using System.Data.Common;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Diagnostics.HealthChecks;

namespace SovereignDomains.Module.Data;

/// <summary>
/// Shared database access for the sovereign-domain services. Resolves the
/// connection string from configuration, lazily opens a pooled data source,
/// and owns per-domain schema initialization. Provider is selected by KoreDb
/// (PostgreSQL or consolidated Azure SQL). Fail-closed: services report
/// not-ready and return 503 on writes when no connection is configured.
/// </summary>
public sealed class SovereignDb
{
    private readonly IConfiguration _config;
    private readonly ILogger<SovereignDb> _log;
    private readonly Lazy<DbDataSource?> _ds;
    private readonly HashSet<string> _initialized = new(StringComparer.Ordinal);
    private readonly object _initLock = new();

    public SovereignDb(IConfiguration config, ILogger<SovereignDb> log)
    {
        _config = config;
        _log = log;
        _ds = new Lazy<DbDataSource?>(() =>
        {
            var provider = KoreDb.Provider(config);
            var cs = KoreDb.IsSqlServer(provider)
                ? KoreDb.ResolveConnectionString(config, null, provider)
                : config.GetConnectionString("Postgres")
                     ?? config.GetConnectionString("Default")
                     ?? config["KORENET_PG_CONNECTION_STRING"]
                     ?? config["Postgres__ConnectionString"];
            if (string.IsNullOrWhiteSpace(cs))
            {
                _log.LogWarning("[SOVEREIGN-DB] no {Provider} connection string configured; domain writes fail closed", provider);
                return null;
            }
            return KoreDb.CreateDataSource(cs, provider);
        });
    }

    public bool Configured => _ds.Value is not null;

    /// <summary>True when the resolved provider is SQL Server / Azure SQL.</summary>
    public bool IsSqlServer => KoreDb.IsSqlServer(KoreDb.Provider(_config));

    public DbDataSource? Source => _ds.Value;

    /// <summary>Executes a query returning rows as dictionaries.</summary>
    public async Task<List<Dictionary<string, object?>>> QueryAsync(
        string sql, CancellationToken ct, params (string Name, object? Value)[] ps)
    {
        var ds = _ds.Value ?? throw new InvalidOperationException("SQL Server connection string (KORENET_SQL_CONNECTION_STRING or ConnectionStrings:FabricSqlDb) is required but not set.");
        await using var conn = await ds.OpenConnectionAsync(ct);
        await using var cmd = conn.Command(KoreDb.Sql(sql));
        foreach (var (n, v) in ps) cmd.AddParam(n, v);
        var rows = new List<Dictionary<string, object?>>();
        await using var rd = await cmd.ExecuteReaderAsync(ct);
        while (await rd.ReadAsync(ct))
        {
            var row = new Dictionary<string, object?>(StringComparer.OrdinalIgnoreCase);
            for (var i = 0; i < rd.FieldCount; i++)
                row[rd.GetName(i)] = rd.IsDBNull(i) ? null : rd.GetValue(i);
            rows.Add(row);
        }
        return rows;
    }

    /// <summary>Executes a non-query, returning affected row count.</summary>
    public async Task<int> ExecuteAsync(
        string sql, CancellationToken ct, params (string Name, object? Value)[] ps)
    {
        var ds = _ds.Value ?? throw new InvalidOperationException("SQL Server connection string (KORENET_SQL_CONNECTION_STRING or ConnectionStrings:FabricSqlDb) is required but not set.");
        await using var conn = await ds.OpenConnectionAsync(ct);
        await using var cmd = conn.Command(KoreDb.Sql(sql));
        foreach (var (n, v) in ps) cmd.AddParam(n, v);
        return await cmd.ExecuteNonQueryAsync(ct);
    }

    /// <summary>Creates the domain schema/table set exactly once per process.</summary>
    public async Task EnsureSchemaAsync(string domain, string ddl, CancellationToken ct)
    {
        var ds = _ds.Value;
        if (ds is null) return;
        lock (_initLock)
        {
            if (!_initialized.Add(domain)) return;
        }
        await using var conn = await ds.OpenConnectionAsync(ct);
        await using var cmd = conn.Command(KoreDb.Ddl(ddl));
        cmd.CommandTimeout = 60;
        await cmd.ExecuteNonQueryAsync(ct);
        _log.LogInformation("[SOVEREIGN-DB] schema ensured for domain {Domain}", domain);
    }
}

/// <summary>Real readiness probe: Postgres connectivity via SELECT 1.</summary>
public sealed class SovereignDbHealthCheck : IHealthCheck
{
    private readonly SovereignDb _db;
    public SovereignDbHealthCheck(SovereignDb db) => _db = db;

    public async Task<HealthCheckResult> CheckHealthAsync(
        HealthCheckContext context, CancellationToken ct = default)
    {
        if (!_db.Configured)
            return HealthCheckResult.Degraded("postgres-not-configured");
        try
        {
            await _db.QueryAsync("SELECT 1", ct);
            return HealthCheckResult.Healthy();
        }
        catch (Exception ex)
        {
            return HealthCheckResult.Unhealthy("postgres-unreachable", ex);
        }
    }
}
