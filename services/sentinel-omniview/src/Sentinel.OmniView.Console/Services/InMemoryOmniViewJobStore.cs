using System;
using System.Data.Common;
using System.Text.Json;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Logging;
using Sentinel.OmniView.Console.Models;

namespace Sentinel.OmniView.Console.Services;

/// <summary>
/// Production PostgreSQL implementation of IOmniViewJobStore.
/// Persists OmniView jobs to Azure PostgreSQL for durability across pod restarts.
/// </summary>
public sealed class PostgresOmniViewJobStore : IOmniViewJobStore
{
    private readonly ILogger<PostgresOmniViewJobStore>? _logger;
    private readonly string _connectionString;
    private readonly bool _isConfigured;

    // Azure PostgreSQL configuration
    private const string DefaultHost = "korenetprog.postgres.database.azure.com";
    private const string DefaultDatabase = "korenet_fabric";
    private const string DefaultUser = "bryanadmin";

    public PostgresOmniViewJobStore(ILogger<PostgresOmniViewJobStore>? logger = null)
    {
        _logger = logger;

        try
        {
            _connectionString = Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "";

            if (string.IsNullOrEmpty(_connectionString))
            {
                var host = Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? DefaultHost;
                var database = Environment.GetEnvironmentVariable("POSTGRES_DATABASE") ?? DefaultDatabase;
                var user = Environment.GetEnvironmentVariable("POSTGRES_USER") ?? DefaultUser;
                var password = Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "";

                _connectionString = $"Host={host};Database={database};Username={user};Password={password};SSL Mode=Require;Trust Server Certificate=true";
            }

            _isConfigured = true;
            _logger?.LogInformation("PostgresOmniViewJobStore initialized with host {Host}", DefaultHost);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize PostgreSQL connection - store will be unavailable");
            _isConfigured = false;
            _connectionString = "";
        }
    }

    public async Task<OmniViewJob> CreateJobAsync(
        OmniViewTriggerRequest request,
        string? triggeredBy,
        string? triggeredByRole,
        CancellationToken ct = default)
    {
        var job = new OmniViewJob
        {
            JobRunId = $"JOB-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
            KrptId = $"KRPT-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Mode = request.Mode,
            Status = OmniViewJobStatus.Pending,
            CreatedAt = DateTime.UtcNow,
            TriggeredBy = triggeredBy,
            TriggeredByRole = triggeredByRole,
            Parameters = new OmniViewJobParameters
            {
                DateFrom = request.DateFrom ?? DateTime.UtcNow.AddDays(-1),
                DateTo = request.DateTo ?? DateTime.UtcNow,
                AccountFilter = request.AccountFilter ?? new List<string>(),
                DryRun = request.DryRun,
                EnforceVisibility = request.EnforceVisibility,
                Profile = request.Profile,
                LickLevel = request.LickLevel,
                AnchorToBlockchain = request.AnchorToBlockchain,
                BroadcastToUll = request.BroadcastToUll,
                GenerateReports = request.GenerateReports,
                ReportFormats = request.ReportFormats ?? new List<string> { "PDF", "JSON" }
            }
        };

        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - job not persisted");
            return job;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.IsSqlServer(KoreDb.Provider())
                ? @"
                INSERT INTO dbo.omniview_jobs (job_run_id, krpt_id, mode, status, created_at, triggered_by, triggered_by_role, parameters_json)
                SELECT @job_run_id, @krpt_id, @mode, @status, @created_at, @triggered_by, @triggered_by_role, @parameters_json
                WHERE NOT EXISTS (SELECT 1 FROM dbo.omniview_jobs WHERE job_run_id = @job_run_id)"
                : @"
                INSERT INTO omniview_jobs (job_run_id, krpt_id, mode, status, created_at, triggered_by, triggered_by_role, parameters_json)
                VALUES (@job_run_id, @krpt_id, @mode, @status, @created_at, @triggered_by, @triggered_by_role, @parameters_json)
                ON CONFLICT (job_run_id) DO NOTHING");

            cmd.AddParam("job_run_id", job.JobRunId);
            cmd.AddParam("krpt_id", job.KrptId);
            cmd.AddParam("mode", (int)job.Mode);
            cmd.AddParam("status", (int)job.Status);
            cmd.AddParam("created_at", job.CreatedAt);
            cmd.AddParam("triggered_by", (object?)job.TriggeredBy ?? DBNull.Value);
            cmd.AddParam("triggered_by_role", (object?)job.TriggeredByRole ?? DBNull.Value);
            cmd.AddParam("parameters_json", JsonSerializer.Serialize(job.Parameters));

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Created OmniView job {JobRunId} in PostgreSQL", job.JobRunId);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to create OmniView job {JobRunId} in PostgreSQL", job.JobRunId);
        }

        return job;
    }

    public async Task<OmniViewJob?> GetJobAsync(string jobRunId, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning null");
            return null;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(KoreDb.Sql(@"
                SELECT job_run_id, krpt_id, mode, status, created_at, started_at, completed_at, 
                       triggered_by, triggered_by_role, parameters_json, summary_json, error_message
                FROM omniview_jobs
                WHERE job_run_id = @job_run_id"));

            cmd.AddParam("job_run_id", jobRunId);

            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (await reader.ReadAsync(ct))
            {
                return MapJobFromReader(reader);
            }

            return null;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get OmniView job {JobRunId} from PostgreSQL", jobRunId);
            return null;
        }
    }

    public async Task<IReadOnlyList<OmniViewJob>> GetJobsAsync(
        int take = 100,
        OmniViewJobStatus? status = null,
        CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning empty list");
            return Array.Empty<OmniViewJob>(); // Production: empty array return
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            var sql = @"
                SELECT job_run_id, krpt_id, mode, status, created_at, started_at, completed_at, 
                       triggered_by, triggered_by_role, parameters_json, summary_json, error_message
                FROM omniview_jobs";

            if (status.HasValue)
            {
                sql += " WHERE status = @status";
            }

            sql += " ORDER BY created_at DESC LIMIT @take";

            await using var cmd = conn.Command(KoreDb.Sql(sql));
            cmd.AddParam("take", take);
            if (status.HasValue)
            {
                cmd.AddParam("status", (int)status.Value);
            }

            var results = new List<OmniViewJob>();
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            while (await reader.ReadAsync(ct))
            {
                results.Add(MapJobFromReader(reader));
            }

            _logger?.LogDebug("Retrieved {Count} OmniView jobs from PostgreSQL", results.Count);
            return results.AsReadOnly();
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get OmniView jobs from PostgreSQL");
            return Array.Empty<OmniViewJob>(); // Production: empty array return
        }
    }

    public async Task<OmniViewJob> UpdateJobStatusAsync(
        string jobRunId,
        OmniViewJobStatus status,
        OmniViewJobSummary? summary = null,
        string? errorMessage = null,
        CancellationToken ct = default)
    {
        var job = await GetJobAsync(jobRunId, ct);
        if (job == null)
        {
            throw new KeyNotFoundException($"Job {jobRunId} not found");
        }

        job.Status = status;

        if (status == OmniViewJobStatus.Running && !job.StartedAt.HasValue)
        {
            job.StartedAt = DateTime.UtcNow;
        }

        if (status == OmniViewJobStatus.Completed || status == OmniViewJobStatus.Failed || status == OmniViewJobStatus.Cancelled)
        {
            job.CompletedAt = DateTime.UtcNow;
        }

        if (summary != null)
        {
            job.Summary = summary;
        }

        if (!string.IsNullOrEmpty(errorMessage))
        {
            job.ErrorMessage = errorMessage;
        }

        if (!_isConfigured)
        {
            return job;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            await using var cmd = conn.Command(@"
                UPDATE omniview_jobs 
                SET status = @status, started_at = @started_at, completed_at = @completed_at,
                    summary_json = @summary_json, error_message = @error_message
                WHERE job_run_id = @job_run_id");

            cmd.AddParam("job_run_id", jobRunId);
            cmd.AddParam("status", (int)status);
            cmd.AddParam("started_at", (object?)job.StartedAt ?? DBNull.Value);
            cmd.AddParam("completed_at", (object?)job.CompletedAt ?? DBNull.Value);
            cmd.AddParam("summary_json", summary != null ? JsonSerializer.Serialize(summary) : DBNull.Value);
            cmd.AddParam("error_message", (object?)errorMessage ?? DBNull.Value);

            await cmd.ExecuteNonQueryAsync(ct);
            _logger?.LogDebug("Updated OmniView job {JobRunId} status to {Status}", jobRunId, status);
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to update OmniView job {JobRunId} in PostgreSQL", jobRunId);
        }

        return job;
    }

    public async Task<int> GetJobCountAsync(OmniViewJobStatus? status = null, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("PostgreSQL is not configured - returning 0");
            return 0;
        }

        try
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);

            var sql = "SELECT COUNT(*) FROM omniview_jobs";
            if (status.HasValue)
            {
                sql += " WHERE status = @status";
            }

            await using var cmd = conn.Command(KoreDb.Sql(sql));
            if (status.HasValue)
            {
                cmd.AddParam("status", (int)status.Value);
            }

            var result = await cmd.ExecuteScalarAsync(ct);
            var count = Convert.ToInt32(result);

            _logger?.LogDebug("OmniView job count: {Count}", count);
            return count;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Failed to get OmniView job count from PostgreSQL");
            return 0;
        }
    }

    private static OmniViewJob MapJobFromReader(DbDataReader reader)
    {
        var job = new OmniViewJob
        {
            JobRunId = reader.GetString(reader.GetOrdinal("job_run_id")),
            KrptId = reader.GetString(reader.GetOrdinal("krpt_id")),
            Mode = (OmniViewJobMode)reader.GetInt32(reader.GetOrdinal("mode")),
            Status = (OmniViewJobStatus)reader.GetInt32(reader.GetOrdinal("status")),
            CreatedAt = reader.GetDateTime(reader.GetOrdinal("created_at"))
        };

        var startedAtOrdinal = reader.GetOrdinal("started_at");
        if (!reader.IsDBNull(startedAtOrdinal))
        {
            job.StartedAt = reader.GetDateTime(startedAtOrdinal);
        }

        var completedAtOrdinal = reader.GetOrdinal("completed_at");
        if (!reader.IsDBNull(completedAtOrdinal))
        {
            job.CompletedAt = reader.GetDateTime(completedAtOrdinal);
        }

        var triggeredByOrdinal = reader.GetOrdinal("triggered_by");
        if (!reader.IsDBNull(triggeredByOrdinal))
        {
            job.TriggeredBy = reader.GetString(triggeredByOrdinal);
        }

        var triggeredByRoleOrdinal = reader.GetOrdinal("triggered_by_role");
        if (!reader.IsDBNull(triggeredByRoleOrdinal))
        {
            job.TriggeredByRole = reader.GetString(triggeredByRoleOrdinal);
        }

        var parametersJsonOrdinal = reader.GetOrdinal("parameters_json");
        if (!reader.IsDBNull(parametersJsonOrdinal))
        {
            var parametersJson = reader.GetString(parametersJsonOrdinal);
            job.Parameters = JsonSerializer.Deserialize<OmniViewJobParameters>(parametersJson) ?? new OmniViewJobParameters();
        }

        var summaryJsonOrdinal = reader.GetOrdinal("summary_json");
        if (!reader.IsDBNull(summaryJsonOrdinal))
        {
            var summaryJson = reader.GetString(summaryJsonOrdinal);
            job.Summary = JsonSerializer.Deserialize<OmniViewJobSummary>(summaryJson);
        }

        var errorMessageOrdinal = reader.GetOrdinal("error_message");
        if (!reader.IsDBNull(errorMessageOrdinal))
        {
            job.ErrorMessage = reader.GetString(errorMessageOrdinal);
        }

        return job;
    }
}
