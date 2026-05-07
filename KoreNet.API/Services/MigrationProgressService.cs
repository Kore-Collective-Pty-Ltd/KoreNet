using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IMigrationProgressService
    {
        Task UpdateProgressAsync(string migrationId, MigrationStage stage, double progressPercent, string message, CancellationToken ct = default);
        Task<MigrationProgress> GetProgressAsync(string migrationId, CancellationToken ct = default);
        Task<TimeSpan> GetEstimatedTimeRemainingAsync(string migrationId, CancellationToken ct = default);
    }

    public class MigrationProgressService : IMigrationProgressService
    {
        private readonly ILogger<MigrationProgressService> _logger;
        private readonly IWebhookService _webhookService;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions ProgressTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };

        public MigrationProgressService(
            ILogger<MigrationProgressService> logger,
            IWebhookService webhookService,
            IDistributedCache cache)
        {
            _logger = logger;
            _webhookService = webhookService;
            _cache = cache;
        }

        private string CacheKey(string migrationId) => $"migration:progress:{migrationId}";

        private async Task<MigrationProgress> GetOrCreateAsync(string migrationId, CancellationToken ct)
        {
            var raw = await _cache.GetStringAsync(CacheKey(migrationId), ct);
            if (raw != null)
                return JsonSerializer.Deserialize<MigrationProgress>(raw)!;
            return new MigrationProgress { MigrationId = migrationId, StartedAt = DateTime.UtcNow };
        }

        public async Task UpdateProgressAsync(
            string migrationId,
            MigrationStage stage,
            double progressPercent,
            string message,
            CancellationToken ct = default)
        {
            var progress = await GetOrCreateAsync(migrationId, ct);

            progress.CurrentStage = stage;
            progress.OverallProgress = progressPercent;
            progress.CurrentMessage = message;
            progress.LastUpdated = DateTime.UtcNow;
            progress.StageHistory.Add(new StageProgress
            {
                Stage = stage,
                Progress = progressPercent,
                Message = message,
                Timestamp = DateTime.UtcNow
            });

            await _cache.SetStringAsync(CacheKey(migrationId), JsonSerializer.Serialize(progress), ProgressTtl, ct);

            _logger.LogInformation("Migration {MigrationId} progress: {Stage} - {Progress}% - {Message}",
                migrationId, stage, progressPercent, message);

            await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
            {
                EventType = "migration.progress.updated",
                Timestamp = DateTime.UtcNow,
                Data = new Dictionary<string, object>
                {
                    ["migrationId"] = migrationId,
                    ["stage"] = stage.ToString(),
                    ["progress"] = progressPercent,
                    ["message"] = message
                }
            }, ct);
        }

        public async Task<MigrationProgress> GetProgressAsync(string migrationId, CancellationToken ct = default)
        {
            var raw = await _cache.GetStringAsync(CacheKey(migrationId), ct);
            if (raw == null) throw new KeyNotFoundException($"Migration {migrationId} not found");
            return JsonSerializer.Deserialize<MigrationProgress>(raw)!;
        }

        public async Task<TimeSpan> GetEstimatedTimeRemainingAsync(string migrationId, CancellationToken ct = default)
        {
            var raw = await _cache.GetStringAsync(CacheKey(migrationId), ct);
            if (raw == null) return TimeSpan.Zero;

            var progress = JsonSerializer.Deserialize<MigrationProgress>(raw)!;
            var elapsed = DateTime.UtcNow - progress.StartedAt;
            var percentComplete = progress.OverallProgress;

            if (percentComplete <= 0) return TimeSpan.FromMinutes(5);

            var totalEstimated = elapsed.TotalSeconds / (percentComplete / 100.0);
            var remaining = totalEstimated - elapsed.TotalSeconds;
            return TimeSpan.FromSeconds(Math.Max(0, remaining));
        }
    }

    public enum MigrationStage
    {
        INITIALIZING = 0,
        VALIDATING_SANDBOX_USER = 10,
        KYC_AML_CHECK = 20,
        BIOMETRIC_VERIFICATION = 30,
        OFAC_SCREENING = 40,
        CREATING_PRODUCTION_USER = 50,
        GENERATING_TOKENS = 60,
        ASSIGNING_ROLES = 70,
        CREATING_VAULT = 80,
        LINKING_BANK_ACCOUNTS = 85,
        ANCHORING_BLOCKCHAIN = 90,
        FINALIZING = 95,
        COMPLETED = 100,
        FAILED = -1
    }

    public class MigrationProgress
    {
        public string MigrationId { get; set; } = string.Empty;
        public MigrationStage CurrentStage { get; set; }
        public double OverallProgress { get; set; }
        public string CurrentMessage { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime LastUpdated { get; set; }
        public List<StageProgress> StageHistory { get; set; } = new();
    }

    public class StageProgress
    {
        public MigrationStage Stage { get; set; }
        public double Progress { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}

        public MigrationProgressService(
            ILogger<MigrationProgressService> logger,
            IWebhookService webhookService)
        {
            _logger = logger;
            _webhookService = webhookService;
        }

        public async Task UpdateProgressAsync(
            string migrationId, 
            MigrationStage stage, 
            double progressPercent, 
            string message, 
            CancellationToken ct = default)
        {
            var progress = _progressCache.GetOrAdd(migrationId, _ => new MigrationProgress
            {
                MigrationId = migrationId,
                StartedAt = DateTime.UtcNow
            });

            progress.CurrentStage = stage;
            progress.OverallProgress = progressPercent;
            progress.CurrentMessage = message;
            progress.LastUpdated = DateTime.UtcNow;
            progress.StageHistory.Add(new StageProgress
            {
                Stage = stage,
                Progress = progressPercent,
                Message = message,
                Timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Migration {MigrationId} progress: {Stage} - {Progress}% - {Message}", 
                migrationId, stage, progressPercent, message);

            // Send real-time WebSocket/webhook update
            await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
            {
                EventType = "migration.progress.updated",
                Timestamp = DateTime.UtcNow,
                Data = new Dictionary<string, object>
                {
                    ["migrationId"] = migrationId,
                    ["stage"] = stage.ToString(),
                    ["progress"] = progressPercent,
                    ["message"] = message
                }
            }, ct);
        }

        public Task<MigrationProgress> GetProgressAsync(string migrationId, CancellationToken ct = default)
        {
            if (_progressCache.TryGetValue(migrationId, out var progress))
            {
                return Task.FromResult(progress); // Production: sync result wrapped
            }

            throw new KeyNotFoundException($"Migration {migrationId} not found");
        }

        public Task<TimeSpan> GetEstimatedTimeRemainingAsync(string migrationId, CancellationToken ct = default)
        {
            if (!_progressCache.TryGetValue(migrationId, out var progress))
            {
                return Task.FromResult(TimeSpan.Zero); // Production: sync result wrapped
            }

            var elapsed = DateTime.UtcNow - progress.StartedAt;
            var percentComplete = progress.OverallProgress;

            if (percentComplete <= 0)
            {
                return Task.FromResult(TimeSpan.FromMinutes(5));
            }

            var totalEstimated = elapsed.TotalSeconds / (percentComplete / 100.0);
            var remaining = totalEstimated - elapsed.TotalSeconds;

            return Task.FromResult(TimeSpan.FromSeconds(Math.Max(0, remaining)));
        }
    }

    public enum MigrationStage
    {
        INITIALIZING = 0,
        VALIDATING_SANDBOX_USER = 10,
        KYC_AML_CHECK = 20,
        BIOMETRIC_VERIFICATION = 30,
        OFAC_SCREENING = 40,
        CREATING_PRODUCTION_USER = 50,
        GENERATING_TOKENS = 60,
        ASSIGNING_ROLES = 70,
        CREATING_VAULT = 80,
        LINKING_BANK_ACCOUNTS = 85,
        ANCHORING_BLOCKCHAIN = 90,
        FINALIZING = 95,
        COMPLETED = 100,
        FAILED = -1
    }

    public class MigrationProgress
    {
        public string MigrationId { get; set; } = string.Empty;
        public MigrationStage CurrentStage { get; set; }
        public double OverallProgress { get; set; }
        public string CurrentMessage { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime LastUpdated { get; set; }
        public List<StageProgress> StageHistory { get; set; } = new();
    }

    public class StageProgress
    {
        public MigrationStage Stage { get; set; }
        public double Progress { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }
}
