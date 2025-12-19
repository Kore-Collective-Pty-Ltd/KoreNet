using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// SENTINEL_GLOBAL_GAPA_RELEASE_V1 - Single-shot trigger wrapper for GAPA release operations.
    /// Implements idempotent execution with no double-fire protection.
    /// Version: 7.7.7
    /// </summary>
    public interface ISentinelGlobalGapaRelease
    {
        Task<SentinelGapaReleaseResult> ExecuteReleaseAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<SentinelGapaReleaseStatus> GetReleaseStatusAsync(string idempotencyKey, CancellationToken ct = default);
        Task<bool> IsAlreadyProcessedAsync(string idempotencyKey, CancellationToken ct = default);
        Task<SentinelGapaReleaseResult> ForceReleaseAsync(GapaInputs inputs, string overrideReason, CancellationToken ct = default);
    }

    public class SentinelGlobalGapaRelease : ISentinelGlobalGapaRelease
    {
        private readonly ILogger<SentinelGlobalGapaRelease> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IGapaPatchCore _gapaPatchCore;

        private static readonly ConcurrentDictionary<string, SentinelGapaReleaseRecord> _completedReleases = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        public SentinelGlobalGapaRelease(
            ILogger<SentinelGlobalGapaRelease> logger,
            IAuditTrail auditTrail,
            IGapaPatchCore gapaPatchCore)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _gapaPatchCore = gapaPatchCore;
        }

        public async Task<SentinelGapaReleaseResult> ExecuteReleaseAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SENTINEL-GAPA");
            _logger.LogInformation("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Starting release for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new SentinelGapaReleaseResult
            {
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var idempotencyKey = ComputeIdempotencyKey(inputs);
                result.IdempotencyKey = idempotencyKey;

                if (_completedReleases.TryGetValue(idempotencyKey, out var existingRecord))
                {
                    _logger.LogInformation("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Already processed - IdempotencyKey: {IdempotencyKey}",
                        idempotencyKey);

                    result.Status = SentinelGapaReleaseStatus.ALREADY_PROCESSED;
                    result.Message = "Release already processed - idempotent execution prevented double-fire";
                    result.PreviousReleaseRecord = existingRecord;
                    result.CompletedAt = DateTime.UtcNow;

                    await _auditTrail.LogAsync("SentinelGapaReleaseIdempotent", new
                    {
                        inputs.GlobalOperationId,
                        idempotencyKey,
                        existingRecord.ConfirmationHash,
                        existingRecord.CompletedAt,
                        traceId
                    });

                    return result;
                }

                var lockKey = idempotencyKey;
                var processingLock = _processingLocks.GetOrAdd(lockKey, _ => new SemaphoreSlim(1, 1));

                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.Status = SentinelGapaReleaseStatus.BLOCKED;
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another release operation is currently in progress for this idempotency key";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                try
                {
                    if (_completedReleases.TryGetValue(idempotencyKey, out existingRecord))
                    {
                        result.Status = SentinelGapaReleaseStatus.ALREADY_PROCESSED;
                        result.Message = "Release already processed (race condition handled)";
                        result.PreviousReleaseRecord = existingRecord;
                        result.CompletedAt = DateTime.UtcNow;
                        return result;
                    }

                    var patchResult = await _gapaPatchCore.ExecuteFullPatchSequenceAsync(inputs, ct);

                    if (!patchResult.Success)
                    {
                        result.Status = SentinelGapaReleaseStatus.BLOCKED;
                        result.ErrorCode = patchResult.ErrorCode;
                        result.ErrorMessage = patchResult.ErrorMessage;
                        result.BlockingReasons = patchResult.BlockingReasons;
                        result.EvidencePointers = new EvidencePointers
                        {
                            GovernanceEvidence = patchResult.GovernanceResult?.TraceId,
                            AttributionEvidence = patchResult.AttributionResult?.TraceId,
                            PostingEvidence = patchResult.PostingResult?.TraceId,
                            CorrespondentEvidence = patchResult.CorrespondentAckResult?.TraceId,
                            UtilisationEvidence = patchResult.UtilisationResult?.TraceId,
                            FinalStateEvidence = patchResult.FinalStateResult?.TraceId
                        };
                        result.CompletedAt = DateTime.UtcNow;

                        await _auditTrail.LogAsync("SentinelGapaReleaseBlocked", new
                        {
                            inputs.GlobalOperationId,
                            idempotencyKey,
                            result.ErrorCode,
                            result.BlockingReasons,
                            traceId
                        });

                        _logger.LogWarning("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Release blocked for {GlobalOperationId}: {ErrorMessage}",
                            inputs.GlobalOperationId, result.ErrorMessage);

                        return result;
                    }

                    var confirmationHash = ComputeConfirmationHash(inputs, patchResult);

                    var releaseRecord = new SentinelGapaReleaseRecord
                    {
                        IdempotencyKey = idempotencyKey,
                        GlobalOperationId = inputs.GlobalOperationId,
                        ConfirmationHash = confirmationHash,
                        EvidencePackId = patchResult.EvidencePack?.EvidenceId,
                        CompletedAt = DateTime.UtcNow,
                        TraceId = traceId,
                        Context = patchResult.Context
                    };

                    _completedReleases[idempotencyKey] = releaseRecord;

                    result.Status = SentinelGapaReleaseStatus.RELEASE_CONFIRMED;
                    result.ConfirmationHash = confirmationHash;
                    result.EvidencePackId = patchResult.EvidencePack?.EvidenceId ?? string.Empty;
                    result.PatchResult = patchResult;
                    result.ReleaseRecord = releaseRecord;
                    result.Message = "GAPA release confirmed - trigger locked";
                    result.CompletedAt = DateTime.UtcNow;

                    await _auditTrail.LogAsync("SentinelGapaReleaseConfirmed", new
                    {
                        inputs.GlobalOperationId,
                        idempotencyKey,
                        confirmationHash,
                        patchResult.EvidencePack?.EvidenceId,
                        traceId,
                        duration = result.Duration.TotalMilliseconds
                    });

                    _logger.LogInformation("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Release confirmed for {GlobalOperationId} - ConfirmationHash: {ConfirmationHash}",
                        inputs.GlobalOperationId, confirmationHash);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SENTINEL_GLOBAL_GAPA_RELEASE_V1: Release failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Status = SentinelGapaReleaseStatus.BLOCKED;
                result.ErrorCode = "RELEASE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                result.BlockingReasons.Add($"Exception: {ex.Message}");
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<SentinelGapaReleaseStatus> GetReleaseStatusAsync(string idempotencyKey, CancellationToken ct = default)
        {
            if (_completedReleases.TryGetValue(idempotencyKey, out _))
            {
                return SentinelGapaReleaseStatus.RELEASE_CONFIRMED;
            }

            if (_processingLocks.TryGetValue(idempotencyKey, out var lockObj) && lockObj.CurrentCount == 0)
            {
                return SentinelGapaReleaseStatus.PROCESSING;
            }

            return SentinelGapaReleaseStatus.NOT_FOUND;
        }

        public async Task<bool> IsAlreadyProcessedAsync(string idempotencyKey, CancellationToken ct = default)
        {
            return _completedReleases.ContainsKey(idempotencyKey);
        }

        public async Task<SentinelGapaReleaseResult> ForceReleaseAsync(GapaInputs inputs, string overrideReason, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("SENTINEL-GAPA-FORCE");
            _logger.LogWarning("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Force release requested for {GlobalOperationId}, Reason: {Reason}, TraceId: {TraceId}",
                inputs.GlobalOperationId, overrideReason, traceId);

            var idempotencyKey = ComputeIdempotencyKey(inputs);

            if (_completedReleases.TryRemove(idempotencyKey, out var removedRecord))
            {
                await _auditTrail.LogAsync("SentinelGapaReleaseForceOverride", new
                {
                    inputs.GlobalOperationId,
                    idempotencyKey,
                    overrideReason,
                    removedRecord.ConfirmationHash,
                    removedRecord.CompletedAt,
                    traceId
                });

                _logger.LogWarning("SENTINEL_GLOBAL_GAPA_RELEASE_V1: Previous release record removed for force override - {GlobalOperationId}",
                    inputs.GlobalOperationId);
            }

            return await ExecuteReleaseAsync(inputs, ct);
        }

        private string ComputeIdempotencyKey(GapaInputs inputs)
        {
            var data = $"{inputs.GlobalOperationId}|{inputs.LedgerId}|{inputs.AccountId}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string ComputeConfirmationHash(GapaInputs inputs, GapaFullPatchResult patchResult)
        {
            var data = JsonSerializer.Serialize(new
            {
                inputs.GlobalOperationId,
                inputs.LedgerId,
                inputs.AccountId,
                patchResult.Context?.IdempotencyKey,
                patchResult.EvidencePack?.EvidenceHash,
                patchResult.CompletedAt
            });

            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return $"GAPA-CONF-{Convert.ToHexString(hash)[..16].ToLower()}";
        }

        private string GenerateTraceId(string prefix)
        {
            return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        }
    }

    public enum SentinelGapaReleaseStatus
    {
        NOT_FOUND,
        PROCESSING,
        RELEASE_CONFIRMED,
        ALREADY_PROCESSED,
        BLOCKED
    }

    public class SentinelGapaReleaseResult
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public SentinelGapaReleaseStatus Status { get; set; }
        public string ConfirmationHash { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public string EvidencePackId { get; set; } = string.Empty;
        public List<string> BlockingReasons { get; set; } = new();
        public EvidencePointers EvidencePointers { get; set; } = new();
        public GapaFullPatchResult PatchResult { get; set; } = new();
        public SentinelGapaReleaseRecord ReleaseRecord { get; set; } = new();
        public SentinelGapaReleaseRecord PreviousReleaseRecord { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public class SentinelGapaReleaseRecord
    {
        public string IdempotencyKey { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string ConfirmationHash { get; set; } = string.Empty;
        public string EvidencePackId { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public GapaContext Context { get; set; } = new();
    }

    public class EvidencePointers
    {
        public string GovernanceEvidence { get; set; } = string.Empty;
        public string AttributionEvidence { get; set; } = string.Empty;
        public string PostingEvidence { get; set; } = string.Empty;
        public string CorrespondentEvidence { get; set; } = string.Empty;
        public string UtilisationEvidence { get; set; } = string.Empty;
        public string FinalStateEvidence { get; set; } = string.Empty;
    }
}
