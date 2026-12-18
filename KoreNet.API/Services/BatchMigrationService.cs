using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public sealed class BatchMigrationState
    {
        private readonly ConcurrentDictionary<string, BatchMigrationStatus> _statuses = new(StringComparer.Ordinal);

        public void Create(BatchMigrationStatus status)
        {
            ArgumentNullException.ThrowIfNull(status);
            if (!_statuses.TryAdd(status.BatchId, Copy(status)))
            {
                throw new InvalidOperationException($"Batch '{status.BatchId}' already exists.");
            }
        }

        public void Update(string batchId, Func<BatchMigrationStatus, BatchMigrationStatus> update)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(batchId);
            ArgumentNullException.ThrowIfNull(update);

            _statuses.AddOrUpdate(
                batchId,
                _ => throw new KeyNotFoundException($"Batch '{batchId}' was not found."),
                (_, current) => Copy(update(Copy(current))));
        }

        public BatchMigrationStatus Get(string batchId)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(batchId);
            if (!_statuses.TryGetValue(batchId, out var status))
            {
                throw new KeyNotFoundException($"Batch '{batchId}' was not found.");
            }

            return Copy(status);
        }

        private static BatchMigrationStatus Copy(BatchMigrationStatus status) => new()
        {
            BatchId = status.BatchId,
            Status = status.Status,
            TotalUsers = status.TotalUsers,
            ProcessedUsers = status.ProcessedUsers,
            SuccessfulMigrations = status.SuccessfulMigrations,
            FailedMigrations = status.FailedMigrations,
            Progress = status.Progress
        };
    }

    public interface IBatchMigrationService
    {
        Task<BatchMigrationResult> MigrateBatchAsync(BatchMigrationRequest request, CancellationToken ct = default);
        Task<BatchMigrationStatus> GetBatchStatusAsync(string batchId, CancellationToken ct = default);
    }

    public class BatchMigrationService : IBatchMigrationService
    {
        private readonly ILogger<BatchMigrationService> _logger;
        private readonly IUserMigrationService _migrationService;
        private readonly IAuditTrail _auditTrail;
        private readonly IWebhookService _webhookService;
        private readonly BatchMigrationState _state;

        private const int MaxConcurrentMigrations = 10;
        private const int MaxBatchSize = 1000;

        public BatchMigrationService(
            ILogger<BatchMigrationService> logger,
            IUserMigrationService migrationService,
            IAuditTrail auditTrail,
            IWebhookService webhookService,
            BatchMigrationState state)
        {
            _logger = logger;
            _migrationService = migrationService;
            _auditTrail = auditTrail;
            _webhookService = webhookService;
            _state = state;
        }

        public async Task<BatchMigrationResult> MigrateBatchAsync(BatchMigrationRequest request, CancellationToken ct = default)
        {
            ValidateRequest(request);
            ct.ThrowIfCancellationRequested();

            var users = request.Users.ToArray();
            var batchId = $"BATCH-{Guid.NewGuid():N}";
            var startedAt = DateTime.UtcNow;
            _logger.LogInformation("Starting batch migration {BatchId} with {Count} users",
                batchId, users.Length);

            var batchResult = new BatchMigrationResult
            {
                BatchId = batchId,
                TotalUsers = users.Length,
                StartedAt = startedAt
            };

            _state.Create(NewStatus(batchId, "QUEUED", users.Length));

            try
            {
                _state.Update(batchId, status => WithState(status, "RUNNING"));
                await _auditTrail.LogAsync("BATCH_MIGRATION_STARTED", new
                {
                    batchId,
                    totalUsers = users.Length,
                    triggerWebhooks = request.TriggerWebhooks,
                    sendNotifications = request.SendNotifications,
                    notificationBehavior = "delegated_to_user_migration_service",
                    timestamp = startedAt
                });

                if (request.TriggerWebhooks)
                {
                    await SendWebhookAsync("batch.migration.started", batchId, users.Length, 0, 0, ct);
                }

                using var semaphore = new SemaphoreSlim(MaxConcurrentMigrations);
                var migrationTasks = users.Select(user => MigrateUserAsync(batchId, user, semaphore, ct)).ToArray();
                var results = await Task.WhenAll(migrationTasks);

                batchResult.SuccessfulMigrations = results.Count(result => result.Success);
                batchResult.FailedMigrations = results.Length - batchResult.SuccessfulMigrations;
                batchResult.CompletedAt = DateTime.UtcNow;
                batchResult.IndividualResults = results.ToList();

                var finalStatus = batchResult.FailedMigrations == 0
                    ? "COMPLETED"
                    : "COMPLETED_WITH_FAILURES";
                _state.Update(batchId, status => WithState(status, finalStatus));

                _logger.LogInformation("Batch migration {BatchId} completed. Success: {Success}, Failed: {Failed}",
                    batchId, batchResult.SuccessfulMigrations, batchResult.FailedMigrations);

                await _auditTrail.LogAsync("BATCH_MIGRATION_COMPLETED", new
                {
                    batchId,
                    totalUsers = batchResult.TotalUsers,
                    successful = batchResult.SuccessfulMigrations,
                    failed = batchResult.FailedMigrations,
                    durationSeconds = (batchResult.CompletedAt - batchResult.StartedAt).TotalSeconds,
                    timestamp = batchResult.CompletedAt
                });

                if (request.TriggerWebhooks)
                {
                    await SendWebhookAsync(
                        "batch.migration.completed",
                        batchId,
                        batchResult.TotalUsers,
                        batchResult.SuccessfulMigrations,
                        batchResult.FailedMigrations,
                        ct);
                }

                return batchResult;
            }
            catch (OperationCanceledException)
            {
                _state.Update(batchId, status => WithState(status, "CANCELED"));
                await _auditTrail.LogAsync("BATCH_MIGRATION_CANCELED", StatusAuditData(batchId));
                throw;
            }
            catch (Exception ex)
            {
                _state.Update(batchId, status => WithState(status, "FAILED"));
                _logger.LogError(ex, "Batch migration {BatchId} failed", batchId);
                await _auditTrail.LogAsync("BATCH_MIGRATION_FAILED", new
                {
                    batchId,
                    errorType = ex.GetType().Name,
                    status = _state.Get(batchId).Status,
                    timestamp = DateTime.UtcNow
                });
                throw;
            }
        }

        public async Task<BatchMigrationStatus> GetBatchStatusAsync(string batchId, CancellationToken ct = default)
        {
            ArgumentException.ThrowIfNullOrWhiteSpace(batchId);
            ct.ThrowIfCancellationRequested();
            var status = _state.Get(batchId);
            await _auditTrail.LogAsync("BATCH_STATUS_QUERIED", new { batchId });
            return status;
        }

        private async Task<UserMigrationResult> MigrateUserAsync(
            string batchId,
            SandboxUserMigrationRequest user,
            SemaphoreSlim semaphore,
            CancellationToken ct)
        {
            await semaphore.WaitAsync(ct);
            UserMigrationResult result;
            try
            {
                result = await _migrationService.MigrateSandboxUserToProductionAsync(user, ct);
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "User migration failed within batch {BatchId} for sandbox user {SandboxUserId}",
                    batchId, user.SandboxUserId);
                result = new UserMigrationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message,
                    ValidationErrors = new List<string> { ex.GetType().Name },
                    Stage = "BATCH_MIGRATION"
                };
            }
            finally
            {
                semaphore.Release();
            }

            _state.Update(batchId, status => WithResult(status, result.Success));
            return result;
        }

        private async Task SendWebhookAsync(
            string eventType,
            string batchId,
            int totalUsers,
            int successful,
            int failed,
            CancellationToken ct)
        {
            try
            {
                await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
                {
                    EventType = eventType,
                    Timestamp = DateTime.UtcNow,
                    Data = new Dictionary<string, object>
                    {
                        ["batchId"] = batchId,
                        ["totalUsers"] = totalUsers,
                        ["successful"] = successful,
                        ["failed"] = failed
                    }
                }, ct);
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Batch webhook {EventType} failed for batch {BatchId}", eventType, batchId);
                await _auditTrail.LogAsync("BATCH_MIGRATION_WEBHOOK_FAILED", new
                {
                    batchId,
                    eventType,
                    errorType = ex.GetType().Name,
                    timestamp = DateTime.UtcNow
                });
            }
        }

        private object StatusAuditData(string batchId)
        {
            var status = _state.Get(batchId);
            return new
            {
                batchId,
                totalUsers = status.TotalUsers,
                processedUsers = status.ProcessedUsers,
                successful = status.SuccessfulMigrations,
                failed = status.FailedMigrations,
                timestamp = DateTime.UtcNow
            };
        }

        private static void ValidateRequest(BatchMigrationRequest request)
        {
            ArgumentNullException.ThrowIfNull(request);
            if (request.Users is null || request.Users.Count == 0)
            {
                throw new ArgumentException("At least one user is required.", nameof(request));
            }

            if (request.Users.Count > MaxBatchSize)
            {
                throw new ArgumentOutOfRangeException(nameof(request), $"A batch cannot contain more than {MaxBatchSize} users.");
            }

            if (request.Users.Any(user => user is null || string.IsNullOrWhiteSpace(user.SandboxUserId)))
            {
                throw new ArgumentException("Every batch user must have a sandbox user ID.", nameof(request));
            }

            var duplicateId = request.Users
                .GroupBy(user => user.SandboxUserId, StringComparer.OrdinalIgnoreCase)
                .FirstOrDefault(group => group.Count() > 1)?.Key;
            if (duplicateId is not null)
            {
                throw new ArgumentException($"Duplicate sandbox user ID '{duplicateId}'.", nameof(request));
            }
        }

        private static BatchMigrationStatus NewStatus(string batchId, string status, int totalUsers) => new()
        {
            BatchId = batchId,
            Status = status,
            TotalUsers = totalUsers,
            Progress = 0
        };

        private static BatchMigrationStatus WithResult(BatchMigrationStatus status, bool success)
        {
            status.ProcessedUsers++;
            if (success)
            {
                status.SuccessfulMigrations++;
            }
            else
            {
                status.FailedMigrations++;
            }

            status.Progress = CalculateProgress(status.ProcessedUsers, status.TotalUsers);
            return status;
        }

        private static BatchMigrationStatus WithState(BatchMigrationStatus status, string state)
        {
            status.Status = state;
            status.Progress = CalculateProgress(status.ProcessedUsers, status.TotalUsers);
            return status;
        }

        private static double CalculateProgress(int processedUsers, int totalUsers)
            => totalUsers == 0 ? 0 : processedUsers * 100.0 / totalUsers;
    }

    public class BatchMigrationRequest
    {
        public List<SandboxUserMigrationRequest> Users { get; set; } = new();
        public bool SendNotifications { get; set; } = true;
        public bool TriggerWebhooks { get; set; } = true;
    }

    public class BatchMigrationResult
    {
        public string BatchId { get; set; } = string.Empty;
        public int TotalUsers { get; set; }
        public int SuccessfulMigrations { get; set; }
        public int FailedMigrations { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<UserMigrationResult> IndividualResults { get; set; } = new();
    }

    public class BatchMigrationStatus
    {
        public string BatchId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int TotalUsers { get; set; }
        public int ProcessedUsers { get; set; }
        public int SuccessfulMigrations { get; set; }
        public int FailedMigrations { get; set; }
        public double Progress { get; set; }
    }
}
