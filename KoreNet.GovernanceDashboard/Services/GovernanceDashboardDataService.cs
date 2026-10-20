using Microsoft.Extensions.Logging;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.GovernanceDashboard.Services;

/// <summary>
/// Data service for the governance dashboard.
/// Reads from PostgreSQL governance_audit_records for real-time decision stream,
/// statistics, and system health indicators.
/// </summary>
public sealed class GovernanceDashboardDataService
{
    private readonly string _connectionString;
    private readonly ILogger<GovernanceDashboardDataService> _logger;

    public GovernanceDashboardDataService(string connectionString, ILogger<GovernanceDashboardDataService> logger)
    {
        _connectionString = connectionString;
        _logger = logger;
    }

    public async Task<List<DashboardAuditRecord>> GetRecentAuditRecordsAsync(int count = 50, CancellationToken ct = default)
    {
        var records = new List<DashboardAuditRecord>();

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", ct))
            {
                return records;
            }

            const string sql = """
                SELECT evaluation_id, transaction_id, correlation_id, operation_type,
                       decision, allowed, reason_code, severity, currency, amount,
                       evaluation_duration_ms, is_revalidation, evaluated_at_utc
                FROM governance_audit_records
                ORDER BY evaluated_at_utc DESC
                LIMIT @Count
                """;

            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("@Count", count);

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                records.Add(new DashboardAuditRecord
                {
                    EvaluationId = reader.GetString(0),
                    TransactionId = reader.GetString(1),
                    CorrelationId = reader.GetString(2),
                    OperationType = reader.GetString(3),
                    Decision = reader.GetInt32(4),
                    Allowed = reader.GetBoolean(5),
                    ReasonCode = reader.GetString(6),
                    Severity = reader.GetInt32(7),
                    Currency = reader.GetString(8),
                    Amount = reader.GetDecimal(9),
                    EvaluationDurationMs = reader.GetDouble(10),
                    IsRevalidation = reader.GetBoolean(11),
                    EvaluatedAtUtc = reader.GetFieldValue<DateTimeOffset>(12)
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch recent audit records for dashboard");
        }

        return records;
    }

    public async Task<DashboardDecisionStats> GetDecisionStatsAsync(CancellationToken ct = default)
    {
        var stats = new DashboardDecisionStats();

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", ct))
            {
                return stats;
            }

            const string sql = """
                SELECT decision, COUNT(*) as count,
                       AVG(evaluation_duration_ms) as avg_duration
                FROM governance_audit_records
                WHERE evaluated_at_utc > DATEADD(hour, -24, SYSUTCDATETIME())
                GROUP BY decision
                """;

            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            await using var reader = await cmd.ExecuteReaderAsync(ct);

            while (await reader.ReadAsync(ct))
            {
                var decision = reader.GetInt32(0);
                var count = reader.GetInt64(1);
                var avgDuration = reader.GetDouble(2);

                stats.DecisionCounts[decision] = count;
                stats.AverageDuration[decision] = avgDuration;
                stats.TotalEvaluations += count;
            }
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch decision stats for dashboard");
        }

        return stats;
    }

    public async Task<DashboardSystemHealth> GetSystemHealthAsync(CancellationToken ct = default)
    {
        var health = new DashboardSystemHealth();

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            if (!await KoreDb.RelationExistsAsync(conn, null, "governance_audit_records", ct))
            {
                health.IsHealthy = false;
                return health;
            }

            // Check for recent KillSwitch triggers
            const string killSwitchSql = """
                SELECT COUNT(*) FROM governance_audit_records
                WHERE decision = 5 AND evaluated_at_utc > DATEADD(hour, -1, SYSUTCDATETIME())
                """;
            await using var ksCmd = conn.Command(KoreDb.Sql(killSwitchSql, null, null));
            health.RecentKillSwitchCount = (long)(await ksCmd.ExecuteScalarAsync(ct) ?? 0);

            // Check for recent rejects
            const string rejectSql = """
                SELECT COUNT(*) FROM governance_audit_records
                WHERE decision = 3 AND evaluated_at_utc > DATEADD(hour, -1, SYSUTCDATETIME())
                """;
            await using var rjCmd = conn.Command(KoreDb.Sql(rejectSql, null, null));
            health.RecentRejectCount = (long)(await rjCmd.ExecuteScalarAsync(ct) ?? 0);

            // Check for recent escalations
            const string escalateSql = """
                SELECT COUNT(*) FROM governance_audit_records
                WHERE decision = 4 AND evaluated_at_utc > DATEADD(hour, -1, SYSUTCDATETIME())
                """;
            await using var esCmd = conn.Command(KoreDb.Sql(escalateSql, null, null));
            health.RecentEscalationCount = (long)(await esCmd.ExecuteScalarAsync(ct) ?? 0);

            // Average governance latency (last hour)
            const string latencySql = """
                SELECT AVG(evaluation_duration_ms) FROM governance_audit_records
                WHERE evaluated_at_utc > DATEADD(hour, -1, SYSUTCDATETIME())
                """;
            await using var latCmd = conn.Command(KoreDb.Sql(latencySql, null, null));
            var latResult = await latCmd.ExecuteScalarAsync(ct);
            health.AverageLatencyMs = latResult is DBNull or null ? 0 : Convert.ToDouble(latResult);

            health.IsHealthy = health.RecentKillSwitchCount == 0;
            health.CheckedAtUtc = DateTimeOffset.UtcNow;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to fetch system health for dashboard");
            health.IsHealthy = false;
        }

        return health;
    }
}

public sealed class DashboardAuditRecord
{
    public string EvaluationId { get; set; } = string.Empty;
    public string TransactionId { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public int Decision { get; set; }
    public bool Allowed { get; set; }
    public string ReasonCode { get; set; } = string.Empty;
    public int Severity { get; set; }
    public string Currency { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public double EvaluationDurationMs { get; set; }
    public bool IsRevalidation { get; set; }
    public DateTimeOffset EvaluatedAtUtc { get; set; }
}

public sealed class DashboardDecisionStats
{
    public Dictionary<int, long> DecisionCounts { get; set; } = new();
    public Dictionary<int, double> AverageDuration { get; set; } = new();
    public long TotalEvaluations { get; set; }
}

public sealed class DashboardSystemHealth
{
    public bool IsHealthy { get; set; }
    public long RecentKillSwitchCount { get; set; }
    public long RecentRejectCount { get; set; }
    public long RecentEscalationCount { get; set; }
    public double AverageLatencyMs { get; set; }
    public DateTimeOffset CheckedAtUtc { get; set; }
}
