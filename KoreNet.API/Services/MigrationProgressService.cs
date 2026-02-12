using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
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
        private readonly ConcurrentDictionary<string, MigrationProgress> _progressCache = new();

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
