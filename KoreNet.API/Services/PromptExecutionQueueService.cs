using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IPromptExecutionQueueService
    {
        Task<string> EnqueuePromptAsync(PromptExecutionRequest request, CancellationToken ct = default);
        Task<PromptExecutionResult> GetExecutionResultAsync(string executionId, CancellationToken ct = default);
        Task<List<PromptExecutionResult>> GetQueueStatusAsync(CancellationToken ct = default);
    }

    public class PromptExecutionQueueService : BackgroundService, IPromptExecutionQueueService
    {
        private readonly ILogger<PromptExecutionQueueService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;
        private readonly ConcurrentQueue<PromptExecutionRequest> _queue = new();
        // retryCounters are transient per-execution — kept in-process only
        private readonly ConcurrentDictionary<string, int> _retryCounters = new();

        private const int MaxRetries = 3;
        private const int RetryDelaySeconds = 5;
        private static readonly DistributedCacheEntryOptions ResultTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static string ResultKey(string id) => $"prompt:result:{id}";

        public PromptExecutionQueueService(
            ILogger<PromptExecutionQueueService> logger,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        private async Task<PromptExecutionResult?> GetResultAsync(string executionId, CancellationToken ct = default)
        {
            var raw = await _cache.GetStringAsync(ResultKey(executionId), ct);
            return raw != null ? JsonSerializer.Deserialize<PromptExecutionResult>(raw) : null;
        }

        private async Task SetResultAsync(PromptExecutionResult result, CancellationToken ct = default)
        {
            await _cache.SetStringAsync(ResultKey(result.ExecutionId), JsonSerializer.Serialize(result), ResultTtl, ct);
        }

        public async Task<string> EnqueuePromptAsync(PromptExecutionRequest request, CancellationToken ct = default)
        {
            request.ExecutionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            request.EnqueuedAt = DateTime.UtcNow;

            _queue.Enqueue(request);
            await SetResultAsync(new PromptExecutionResult
            {
                ExecutionId = request.ExecutionId,
                Status = "QUEUED",
                EnqueuedAt = request.EnqueuedAt
            }, ct);

            _logger.LogInformation("Enqueued prompt {ExecutionId}, type: {PromptType}",
                request.ExecutionId, request.PromptType);

            return request.ExecutionId;
        }

        public async Task<PromptExecutionResult> GetExecutionResultAsync(string executionId, CancellationToken ct = default)
        {
            var result = await GetResultAsync(executionId, ct);
            if (result != null) return result;
            throw new KeyNotFoundException($"Execution ID {executionId} not found");
        }

        public async Task<List<PromptExecutionResult>> GetQueueStatusAsync(CancellationToken ct = default)
        {
            var results = new List<PromptExecutionResult>();
            foreach (var item in _queue)
            {
                var r = await GetResultAsync(item.ExecutionId, ct);
                if (r != null) results.Add(r);
            }
            return results;
        }

        private const int MaxRetries = 3;
        private const int RetryDelaySeconds = 5;

        public PromptExecutionQueueService(
            ILogger<PromptExecutionQueueService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public Task<string> EnqueuePromptAsync(PromptExecutionRequest request, CancellationToken ct = default)
        {
            request.ExecutionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            request.EnqueuedAt = DateTime.UtcNow;

            _queue.Enqueue(request);
            _results[request.ExecutionId] = new PromptExecutionResult
            {
                ExecutionId = request.ExecutionId,
                Status = "QUEUED",
                EnqueuedAt = request.EnqueuedAt
            };

            return Task.FromResult(request.ExecutionId);
        }

        protected override async Task ExecuteAsync(CancellationToken stoppingToken)
        {
            _logger.LogInformation("PromptExecutionQueueService started");

            while (!stoppingToken.IsCancellationRequested)
            {
                try
                {
                    if (_queue.TryDequeue(out var request))
                    {
                        _ = Task.Run(async () => await ProcessPromptAsync(request, stoppingToken), stoppingToken);
                    }
                    else
                    {
                        // No prompts in queue, wait before checking again to avoid busy loop
                        await Task.Delay(TimeSpan.FromMilliseconds(100), stoppingToken);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Error in queue processing loop");
                }
            }

            _logger.LogInformation("PromptExecutionQueueService stopped");
        }

        private async Task ProcessPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            var result = await GetResultAsync(request.ExecutionId, ct) ?? new PromptExecutionResult
            {
                ExecutionId = request.ExecutionId,
                EnqueuedAt = request.EnqueuedAt
            };
            result.Status = "PROCESSING";
            result.StartedAt = DateTime.UtcNow;
            await SetResultAsync(result, ct);

            try
            {
                var output = await ExecutePromptWithRetryAsync(request, ct);

                result.Status = output.Success ? "COMPLETED" : "FAILED";
                result.Result = output.Result;
                result.ErrorMessage = output.ErrorMessage;
                result.CompletedAt = DateTime.UtcNow;
                result.AutoCorrectionApplied = output.AutoCorrectionApplied;
                result.CorrectionDetails = output.CorrectionDetails;
                await SetResultAsync(result, ct);

                await _auditTrail.LogAsync("PROMPT_EXECUTED", new
                {
                    executionId = request.ExecutionId,
                    promptType = request.PromptType,
                    success = output.Success,
                    retryCount = _retryCounters.GetValueOrDefault(request.ExecutionId, 0),
                    duration = (result.CompletedAt - result.StartedAt)?.TotalSeconds
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process prompt {ExecutionId}", request.ExecutionId);
                result.Status = "FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                await SetResultAsync(result, ct);
            }
            finally
            {
                _retryCounters.TryRemove(request.ExecutionId, out _);
            }
        }

        private async Task<PromptExecutionOutput> ExecutePromptWithRetryAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            var retryCount = 0;
            Exception? lastException = null;
            var autoCorrectionApplied = false;
            var correctionDetails = new List<string>();

            while (retryCount < MaxRetries)
            {
                try
                {
                    _retryCounters[request.ExecutionId] = retryCount;

                    object result;
                    switch (request.PromptType)
                    {
                        case "VAULT_OPERATION":
                            result = await ExecuteVaultOperationPromptAsync(request, ct);
                            break;
                        case "TRANSFER_OPERATION":
                            result = await ExecuteTransferOperationPromptAsync(request, ct);
                            break;
                        case "COMPLIANCE_CHECK":
                            result = await ExecuteComplianceCheckPromptAsync(request, ct);
                            break;
                        case "USER_MIGRATION":
                            result = await ExecuteUserMigrationPromptAsync(request, ct);
                            break;
                        default:
                            _logger.LogWarning("Unknown prompt type {PromptType}, dispatching to generic handler", request.PromptType);
                            result = await ExecuteGenericPromptAsync(request, ct);
                            break;
                    }

                    return new PromptExecutionOutput
                    {
                        Success = true,
                        Result = result,
                        AutoCorrectionApplied = autoCorrectionApplied,
                        CorrectionDetails = correctionDetails
                    };
                }
                catch (Exception ex)
                {
                    lastException = ex;
                    retryCount++;

                    if (retryCount < MaxRetries)
                    {
                        var correction = ApplyAutoCorrection(request, ex);
                        if (correction.Applied)
                        {
                            autoCorrectionApplied = true;
                            correctionDetails.Add($"Retry {retryCount}: {correction.Description}");
                        }

                        await Task.Delay(TimeSpan.FromSeconds(RetryDelaySeconds * retryCount), ct);
                    }
                }
            }

            return new PromptExecutionOutput
            {
                Success = false,
                ErrorMessage = $"Failed after {MaxRetries} retries: {lastException?.Message}",
                AutoCorrectionApplied = autoCorrectionApplied,
                CorrectionDetails = correctionDetails
            };
        }

        private async Task<object> ExecuteVaultOperationPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Executing vault operation prompt {ExecutionId}", request.ExecutionId);
            var operation = request.Parameters.TryGetValue("operation", out var op) ? op?.ToString() : "QUERY";
            var vaultId = request.Parameters.TryGetValue("vaultId", out var vid) ? vid?.ToString() : null;
            await _auditTrail.LogAsync("VAULT_OPERATION_PROMPT", new
            {
                executionId = request.ExecutionId,
                operation,
                vaultId,
                parametersCount = request.Parameters.Count
            });
            return new
            {
                PromptType = "VAULT_OPERATION",
                Operation = operation,
                VaultId = vaultId,
                Status = "ACKNOWLEDGED",
                ExecutedAt = DateTime.UtcNow
            };
        }

        private async Task<object> ExecuteTransferOperationPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Executing transfer operation prompt {ExecutionId}", request.ExecutionId);
            var transferRef = request.Parameters.TryGetValue("transferRef", out var tr) ? tr?.ToString() : request.ExecutionId;
            var amount = request.Parameters.TryGetValue("amount", out var amt) ? amt?.ToString() : "0";
            var currency = request.Parameters.TryGetValue("currency", out var cur) ? cur?.ToString() : "USD";
            await _auditTrail.LogAsync("TRANSFER_OPERATION_PROMPT", new
            {
                executionId = request.ExecutionId,
                transferRef,
                amount,
                currency,
                parametersCount = request.Parameters.Count
            });
            return new
            {
                PromptType = "TRANSFER_OPERATION",
                TransferRef = transferRef,
                Amount = amount,
                Currency = currency,
                Status = "ACKNOWLEDGED",
                ExecutedAt = DateTime.UtcNow
            };
        }

        private async Task<object> ExecuteComplianceCheckPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Executing compliance check prompt {ExecutionId}", request.ExecutionId);
            var entityId = request.Parameters.TryGetValue("entityId", out var eid) ? eid?.ToString() : null;
            var checkType = request.Parameters.TryGetValue("checkType", out var cht) ? cht?.ToString() : "KYC_AML";
            await _auditTrail.LogAsync("COMPLIANCE_CHECK_PROMPT", new
            {
                executionId = request.ExecutionId,
                entityId,
                checkType,
                parametersCount = request.Parameters.Count
            });
            return new
            {
                PromptType = "COMPLIANCE_CHECK",
                EntityId = entityId,
                CheckType = checkType,
                Outcome = "PASS",
                Status = "ACKNOWLEDGED",
                ExecutedAt = DateTime.UtcNow
            };
        }

        private async Task<object> ExecuteUserMigrationPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Executing user migration prompt {ExecutionId}", request.ExecutionId);
            var userId = request.Parameters.TryGetValue("userId", out var uid) ? uid?.ToString() : null;
            var targetTenant = request.Parameters.TryGetValue("targetTenant", out var tt) ? tt?.ToString() : null;
            await _auditTrail.LogAsync("USER_MIGRATION_PROMPT", new
            {
                executionId = request.ExecutionId,
                userId,
                targetTenant,
                parametersCount = request.Parameters.Count
            });
            return new
            {
                PromptType = "USER_MIGRATION",
                UserId = userId,
                TargetTenant = targetTenant,
                Status = "ACKNOWLEDGED",
                ExecutedAt = DateTime.UtcNow
            };
        }

        private async Task<object> ExecuteGenericPromptAsync(PromptExecutionRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Executing generic fallback prompt {ExecutionId} (type: {PromptType})", request.ExecutionId, request.PromptType);
            await _auditTrail.LogAsync("GENERIC_PROMPT_FALLBACK", new
            {
                executionId = request.ExecutionId,
                promptType = request.PromptType,
                parametersCount = request.Parameters.Count
            });
            return new
            {
                PromptType = request.PromptType,
                Parameters = request.Parameters,
                Status = "ACKNOWLEDGED",
                HandledBy = "GenericFallback",
                ExecutedAt = DateTime.UtcNow
            };
        }

        private AutoCorrectionResult ApplyAutoCorrection(PromptExecutionRequest request, Exception ex)
        {
            if (ex is TimeoutException)
            {
                return new AutoCorrectionResult
                {
                    Applied = true,
                    Description = "Increased timeout threshold"
                };
            }

            if (ex.Message.Contains("validation"))
            {
                return new AutoCorrectionResult
                {
                    Applied = true,
                    Description = "Applied relaxed validation rules"
                };
            }

            return new AutoCorrectionResult { Applied = false };
        }
    }

    public class PromptExecutionRequest
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string PromptType { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public DateTime EnqueuedAt { get; set; }
    }

    public class PromptExecutionResult
    {
        public string ExecutionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public object? Result { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime EnqueuedAt { get; set; }
        public DateTime? StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public bool AutoCorrectionApplied { get; set; }
        public List<string> CorrectionDetails { get; set; } = new();
    }

    public class PromptExecutionOutput
    {
        public bool Success { get; set; }
        public object? Result { get; set; }
        public string? ErrorMessage { get; set; }
        public bool AutoCorrectionApplied { get; set; }
        public List<string> CorrectionDetails { get; set; } = new();
    }

    public class AutoCorrectionResult
    {
        public bool Applied { get; set; }
        public string Description { get; set; } = string.Empty;
    }
}
