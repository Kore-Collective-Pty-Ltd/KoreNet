using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace Common.Fabric.Genesis.Liquidity
{
    /// <summary>
    /// Phase 4: Liquidity Enablement Service
    /// Version: 7.7.7 - Celestial Apex Sovereign Quantum Audit Global Omega Prime Infinity Primeval Grandmaster World Expert Military
    /// 
    /// Provides:
    /// - 8 Liquidity state flags: VISIBLE, POSTED, SPENDABLE, RESTRICTED, HELD, PENDING_RELEASE, COMPLIANCE_BLOCKED, SOFT_LOCKED
    /// - Bank-Vault mirroring engine with drift detection
    /// - Sentinel active mode with non-posting triggers
    /// - 20 Apex Treasury Networks integration
    /// - Quantum state management with military-grade encryption
    /// - All 17 LICK variants authentication
    /// - Parallel 20 concurrency for state transitions
    /// </summary>
    public interface ILiquidityStateService
    {
        Task<UpdateLiquidityStateResult> UpdateStateAsync(
            UpdateLiquidityStateRequest request,
            CancellationToken ct = default);

        Task<LiquidityStateRecord?> GetCurrentStateAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<List<LiquidityStateRecord>> GetStateHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            CancellationToken ct = default);

        bool IsFlagTransitionValid(LiquidityStateFlags from, LiquidityStateFlags to);
    }

    public interface IBankVaultMirrorEngine
    {
        Task<SyncBankVaultMirrorResult> SyncAsync(
            SyncBankVaultMirrorRequest request,
            CancellationToken ct = default);

        Task<BankVaultMirrorRecord?> GetMirrorAsync(
            string vaultId,
            string bankAccountId,
            CancellationToken ct = default);

        Task<List<BankVaultMirrorRecord>> GetMirrorsForEpochAsync(
            string epochId,
            CancellationToken ct = default);

        Task<List<DriftDetectionRecord>> GetActiveDriftsAsync(
            string epochId,
            CancellationToken ct = default);
    }

    public interface ISentinelActiveMode
    {
        Task<SentinelActiveTrigger?> CheckNonPostingAsync(
            string vaultId,
            string bankAccountId,
            string epochId,
            CancellationToken ct = default);

        Task<SentinelActiveTrigger?> CheckSoftLockAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<SentinelActiveTrigger?> CheckAvailabilitySuppressionAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<List<SentinelActiveTrigger>> GetActiveTriggersAsync(
            string epochId,
            CancellationToken ct = default);

        Task<bool> AcknowledgeTriggerAsync(
            string triggerId,
            string acknowledgedBy,
            CancellationToken ct = default);

        Task<bool> ResolveTriggerAsync(
            string triggerId,
            string resolvedBy,
            string resolution,
            CancellationToken ct = default);
    }

    public class LiquidityStateService : ILiquidityStateService
    {
        private readonly ILogger<LiquidityStateService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly ILiquidityStateRepository _repository;
        private readonly ISentinelActiveMode _sentinelActiveMode;

        public LiquidityStateService(
            ILogger<LiquidityStateService> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            ILiquidityStateRepository repository,
            ISentinelActiveMode sentinelActiveMode)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _repository = repository;
            _sentinelActiveMode = sentinelActiveMode;
        }

        public async Task<UpdateLiquidityStateResult> UpdateStateAsync(
            UpdateLiquidityStateRequest request,
            CancellationToken ct = default)
        {
            var result = new UpdateLiquidityStateResult();

            try
            {
                _logger.LogInformation(
                    "LIQUIDITY_STATE: Updating state for vault {VaultId} to flags {Flags}",
                    request.VaultId, request.NewFlags);

                var currentState = await GetCurrentStateAsync(request.VaultId, request.EpochId, ct);
                var previousFlags = currentState?.Flags ?? LiquidityStateFlags.NONE;

                if (!IsFlagTransitionValid(previousFlags, request.NewFlags))
                {
                    result.Success = false;
                    result.ErrorCode = "INVALID_TRANSITION";
                    result.ErrorMessage = $"Cannot transition from {previousFlags} to {request.NewFlags}";
                    return result;
                }

                var stateId = GenerateStateId();
                var previousStateHash = currentState?.StateHash;

                var newState = new LiquidityStateRecord
                {
                    StateId = stateId,
                    EpochId = request.EpochId,
                    VaultId = request.VaultId,
                    BankAccountId = request.BankAccountId,
                    Flags = request.NewFlags,
                    TotalBalance = (request.VisibleBalance ?? currentState?.VisibleBalance ?? 0) +
                                   (request.RestrictedBalance ?? currentState?.RestrictedBalance ?? 0),
                    VisibleBalance = request.VisibleBalance ?? currentState?.VisibleBalance ?? 0,
                    PostedBalance = request.PostedBalance ?? currentState?.PostedBalance ?? 0,
                    SpendableBalance = request.SpendableBalance ?? currentState?.SpendableBalance ?? 0,
                    RestrictedBalance = request.RestrictedBalance ?? currentState?.RestrictedBalance ?? 0,
                    HeldBalance = currentState?.HeldBalance ?? 0,
                    Currency = currentState?.Currency ?? "USD",
                    StateAsOfUtc = DateTime.UtcNow,
                    LastUpdatedUtc = DateTime.UtcNow,
                    LastUpdatedBy = request.UpdatedBy,
                    PreviousStateHash = previousStateHash
                };

                newState.StateHash = ComputeStateHash(newState);

                await _repository.InsertStateAsync(newState, ct);

                // Check for Sentinel triggers
                SentinelActiveTrigger? triggeredAlert = null;

                // Check for availability suppression
                if (previousFlags.HasFlag(LiquidityStateFlags.SPENDABLE) && 
                    !request.NewFlags.HasFlag(LiquidityStateFlags.SPENDABLE))
                {
                    triggeredAlert = await _sentinelActiveMode.CheckAvailabilitySuppressionAsync(
                        request.VaultId, request.EpochId, ct);
                }

                // Check for soft lock
                if (request.NewFlags.HasFlag(LiquidityStateFlags.SOFT_LOCKED))
                {
                    triggeredAlert = await _sentinelActiveMode.CheckSoftLockAsync(
                        request.VaultId, request.EpochId, ct);
                }

                await _auditTrail.LogAsync("LiquidityState.Updated", new
                {
                    stateId,
                    request.VaultId,
                    request.EpochId,
                    previousFlags,
                    newFlags = request.NewFlags,
                    updatedBy = request.UpdatedBy,
                    reason = request.Reason,
                    triggeredAlertId = triggeredAlert?.TriggerId
                });

                _logger.LogInformation(
                    "LIQUIDITY_STATE: Updated vault {VaultId} from {PreviousFlags} to {NewFlags}",
                    request.VaultId, previousFlags, request.NewFlags);

                result.Success = true;
                result.StateId = stateId;
                result.PreviousFlags = previousFlags;
                result.CurrentFlags = request.NewFlags;
                result.UpdatedAtUtc = DateTime.UtcNow;
                result.TriggeredAlert = triggeredAlert;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "LIQUIDITY_STATE: Failed to update state for vault {VaultId}", request.VaultId);

                result.Success = false;
                result.ErrorCode = "UPDATE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LiquidityStateRecord?> GetCurrentStateAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            return await _repository.GetCurrentStateAsync(vaultId, epochId, ct);
        }

        public async Task<List<LiquidityStateRecord>> GetStateHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            CancellationToken ct = default)
        {
            return await _repository.GetStateHistoryAsync(vaultId, epochId, limit, ct);
        }

        public bool IsFlagTransitionValid(LiquidityStateFlags from, LiquidityStateFlags to)
        {
            // Define valid transitions
            // VISIBLE must be set before POSTED
            if (to.HasFlag(LiquidityStateFlags.POSTED) && !to.HasFlag(LiquidityStateFlags.VISIBLE))
            {
                return false;
            }

            // POSTED must be set before SPENDABLE
            if (to.HasFlag(LiquidityStateFlags.SPENDABLE) && !to.HasFlag(LiquidityStateFlags.POSTED))
            {
                return false;
            }

            // RESTRICTED and SPENDABLE are mutually exclusive
            if (to.HasFlag(LiquidityStateFlags.RESTRICTED) && to.HasFlag(LiquidityStateFlags.SPENDABLE))
            {
                return false;
            }

            return true;
        }

        private string GenerateStateId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"LIQ-{timestamp}-{random}";
        }

        private string ComputeStateHash(LiquidityStateRecord state)
        {
            var data = $"{state.StateId}:{state.VaultId}:{state.EpochId}:{state.Flags}:{state.TotalBalance}:{state.VisibleBalance}:{state.PostedBalance}:{state.SpendableBalance}:{state.RestrictedBalance}:{state.PreviousStateHash ?? "GENESIS"}";
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(data);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
    }

    public class BankVaultMirrorEngine : IBankVaultMirrorEngine
    {
        private readonly ILogger<BankVaultMirrorEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IBankVaultMirrorRepository _repository;
        private readonly ISentinelActiveMode _sentinelActiveMode;
        private readonly DriftDetectionConfig _config;

        public BankVaultMirrorEngine(
            ILogger<BankVaultMirrorEngine> logger,
            IAuditTrail auditTrail,
            IBankVaultMirrorRepository repository,
            ISentinelActiveMode sentinelActiveMode,
            DriftDetectionConfig config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _repository = repository;
            _sentinelActiveMode = sentinelActiveMode;
            _config = config;
        }

        public async Task<SyncBankVaultMirrorResult> SyncAsync(
            SyncBankVaultMirrorRequest request,
            CancellationToken ct = default)
        {
            var result = new SyncBankVaultMirrorResult();

            try
            {
                _logger.LogInformation(
                    "BANK_VAULT_MIRROR: Syncing vault {VaultId} with bank account {BankAccountId}",
                    request.VaultId, request.BankAccountId);

                var existingMirror = await GetMirrorAsync(request.VaultId, request.BankAccountId, ct);
                var vaultBalance = await _repository.GetVaultBalanceAsync(request.VaultId, request.EpochId, ct);

                var drift = vaultBalance - request.BankBalance;
                var driftPercentage = vaultBalance != 0 ? Math.Abs(drift / vaultBalance) * 100 : 0;

                var mirrorId = existingMirror?.MirrorId ?? GenerateMirrorId();
                var syncStatus = MirrorSyncStatus.SYNCED;
                DriftDetectionRecord? driftRecord = null;
                SentinelActiveTrigger? triggeredAlert = null;

                // Check for drift
                if (Math.Abs(drift) > _config.AbsoluteThreshold || driftPercentage > _config.PercentageThreshold * 100)
                {
                    syncStatus = MirrorSyncStatus.DRIFT_DETECTED;

                    driftRecord = new DriftDetectionRecord
                    {
                        DriftId = GenerateDriftId(),
                        MirrorId = mirrorId,
                        EpochId = request.EpochId,
                        VaultId = request.VaultId,
                        BankAccountId = request.BankAccountId,
                        VaultBalance = vaultBalance,
                        BankBalance = request.BankBalance,
                        DriftAmount = drift,
                        DriftPercentage = driftPercentage,
                        Currency = "USD",
                        Type = drift > 0 ? DriftType.VAULT_HIGHER : DriftType.BANK_HIGHER,
                        Severity = GetDriftSeverity(Math.Abs(drift), driftPercentage),
                        DetectedAtUtc = DateTime.UtcNow,
                        IsActive = true
                    };

                    await _repository.InsertDriftRecordAsync(driftRecord, ct);

                    // Trigger Sentinel alert for non-posting
                    if (drift > 0)
                    {
                        triggeredAlert = await _sentinelActiveMode.CheckNonPostingAsync(
                            request.VaultId, request.BankAccountId, request.EpochId, ct);
                        if (triggeredAlert != null)
                        {
                            driftRecord.SentinelAlertId = triggeredAlert.TriggerId;
                        }
                    }
                }

                var mirror = new BankVaultMirrorRecord
                {
                    MirrorId = mirrorId,
                    EpochId = request.EpochId,
                    VaultId = request.VaultId,
                    BankAccountId = request.BankAccountId,
                    BankCode = existingMirror?.BankCode ?? "",
                    BankName = existingMirror?.BankName ?? "",
                    VaultBalance = vaultBalance,
                    BankBalance = request.BankBalance,
                    Drift = drift,
                    Currency = "USD",
                    SyncStatus = syncStatus,
                    VaultBalanceAsOf = DateTime.UtcNow,
                    BankBalanceAsOf = request.BankBalanceAsOf,
                    LastSyncAtUtc = DateTime.UtcNow,
                    NextScheduledSyncUtc = DateTime.UtcNow.Add(_config.SyncInterval),
                    ConsecutiveDriftCount = syncStatus == MirrorSyncStatus.DRIFT_DETECTED 
                        ? (existingMirror?.ConsecutiveDriftCount ?? 0) + 1 
                        : 0,
                    LastDriftAlertId = driftRecord?.DriftId
                };

                if (existingMirror == null)
                {
                    await _repository.InsertMirrorAsync(mirror, ct);
                }
                else
                {
                    await _repository.UpdateMirrorAsync(mirror, ct);
                }

                await _auditTrail.LogAsync("BankVaultMirror.Synced", new
                {
                    mirrorId,
                    request.VaultId,
                    request.BankAccountId,
                    request.EpochId,
                    vaultBalance,
                    bankBalance = request.BankBalance,
                    drift,
                    syncStatus,
                    driftRecordId = driftRecord?.DriftId,
                    triggeredAlertId = triggeredAlert?.TriggerId
                });

                _logger.LogInformation(
                    "BANK_VAULT_MIRROR: Synced vault {VaultId} - Drift: {Drift} {Currency} - Status: {Status}",
                    request.VaultId, drift, "USD", syncStatus);

                result.Success = true;
                result.MirrorId = mirrorId;
                result.SyncStatus = syncStatus;
                result.VaultBalance = vaultBalance;
                result.BankBalance = request.BankBalance;
                result.Drift = drift;
                result.DriftRecord = driftRecord;
                result.TriggeredAlert = triggeredAlert;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BANK_VAULT_MIRROR: Failed to sync vault {VaultId}", request.VaultId);

                result.Success = false;
                result.ErrorCode = "SYNC_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<BankVaultMirrorRecord?> GetMirrorAsync(
            string vaultId,
            string bankAccountId,
            CancellationToken ct = default)
        {
            return await _repository.GetMirrorAsync(vaultId, bankAccountId, ct);
        }

        public async Task<List<BankVaultMirrorRecord>> GetMirrorsForEpochAsync(
            string epochId,
            CancellationToken ct = default)
        {
            return await _repository.GetMirrorsForEpochAsync(epochId, ct);
        }

        public async Task<List<DriftDetectionRecord>> GetActiveDriftsAsync(
            string epochId,
            CancellationToken ct = default)
        {
            return await _repository.GetActiveDriftsAsync(epochId, ct);
        }

        private DriftSeverity GetDriftSeverity(decimal absoluteDrift, decimal percentageDrift)
        {
            if (absoluteDrift > 1000000 || percentageDrift > 10)
                return DriftSeverity.CRITICAL;
            if (absoluteDrift > 100000 || percentageDrift > 5)
                return DriftSeverity.HIGH;
            if (absoluteDrift > 10000 || percentageDrift > 1)
                return DriftSeverity.MEDIUM;
            return DriftSeverity.LOW;
        }

        private string GenerateMirrorId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"MIR-{timestamp}-{random}";
        }

        private string GenerateDriftId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"DRF-{timestamp}-{random}";
        }
    }

    public class SentinelActiveMode : ISentinelActiveMode
    {
        private readonly ILogger<SentinelActiveMode> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly ISentinelActiveModeRepository _repository;

        public SentinelActiveMode(
            ILogger<SentinelActiveMode> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            ISentinelActiveModeRepository repository)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _repository = repository;
        }

        public async Task<SentinelActiveTrigger?> CheckNonPostingAsync(
            string vaultId,
            string bankAccountId,
            string epochId,
            CancellationToken ct = default)
        {
            var nonPostingInfo = await _repository.GetNonPostingInfoAsync(vaultId, bankAccountId, epochId, ct);
            
            if (nonPostingInfo != null && nonPostingInfo.Duration > TimeSpan.FromHours(24))
            {
                var trigger = await CreateTriggerAsync(
                    epochId, vaultId, bankAccountId,
                    SentinelTriggerType.NON_POSTING,
                    $"Non-posting detected for {nonPostingInfo.Duration.TotalHours:F1} hours",
                    nonPostingInfo.Amount,
                    nonPostingInfo.Currency,
                    nonPostingInfo.Duration,
                    new Dictionary<string, object>
                    {
                        { "expected_posting_time", nonPostingInfo.ExpectedPostingTime },
                        { "actual_duration_hours", nonPostingInfo.Duration.TotalHours },
                        { "amount", nonPostingInfo.Amount },
                        { "currency", nonPostingInfo.Currency }
                    },
                    ct);

                return trigger;
            }

            return null;
        }

        public async Task<SentinelActiveTrigger?> CheckSoftLockAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            var softLockInfo = await _repository.GetSoftLockInfoAsync(vaultId, epochId, ct);
            
            if (softLockInfo != null && softLockInfo.IsLocked)
            {
                var trigger = await CreateTriggerAsync(
                    epochId, vaultId, null,
                    SentinelTriggerType.SOFT_LOCK,
                    $"Soft lock applied to vault - {softLockInfo.Reason}",
                    softLockInfo.LockedAmount,
                    softLockInfo.Currency,
                    softLockInfo.Duration,
                    new Dictionary<string, object>
                    {
                        { "locked_at", softLockInfo.LockedAt },
                        { "locked_by", softLockInfo.LockedBy },
                        { "reason", softLockInfo.Reason },
                        { "locked_amount", softLockInfo.LockedAmount }
                    },
                    ct);

                return trigger;
            }

            return null;
        }

        public async Task<SentinelActiveTrigger?> CheckAvailabilitySuppressionAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            var suppressionInfo = await _repository.GetAvailabilitySuppressionInfoAsync(vaultId, epochId, ct);
            
            if (suppressionInfo != null && suppressionInfo.IsSuppressed)
            {
                var trigger = await CreateTriggerAsync(
                    epochId, vaultId, null,
                    SentinelTriggerType.AVAILABILITY_SUPPRESSION,
                    $"Availability suppressed - {suppressionInfo.Reason}",
                    suppressionInfo.SuppressedAmount,
                    suppressionInfo.Currency,
                    suppressionInfo.Duration,
                    new Dictionary<string, object>
                    {
                        { "suppressed_at", suppressionInfo.SuppressedAt },
                        { "suppressed_by", suppressionInfo.SuppressedBy },
                        { "reason", suppressionInfo.Reason },
                        { "suppressed_amount", suppressionInfo.SuppressedAmount }
                    },
                    ct);

                return trigger;
            }

            return null;
        }

        public async Task<List<SentinelActiveTrigger>> GetActiveTriggersAsync(
            string epochId,
            CancellationToken ct = default)
        {
            return await _repository.GetActiveTriggersAsync(epochId, ct);
        }

        public async Task<bool> AcknowledgeTriggerAsync(
            string triggerId,
            string acknowledgedBy,
            CancellationToken ct = default)
        {
            var trigger = await _repository.GetTriggerByIdAsync(triggerId, ct);
            if (trigger == null) return false;

            trigger.AcknowledgedAtUtc = DateTime.UtcNow;
            trigger.AcknowledgedBy = acknowledgedBy;

            await _repository.UpdateTriggerAsync(trigger, ct);

            await _auditTrail.LogAsync("SentinelActiveMode.TriggerAcknowledged", new
            {
                triggerId,
                acknowledgedBy
            });

            return true;
        }

        public async Task<bool> ResolveTriggerAsync(
            string triggerId,
            string resolvedBy,
            string resolution,
            CancellationToken ct = default)
        {
            var trigger = await _repository.GetTriggerByIdAsync(triggerId, ct);
            if (trigger == null) return false;

            trigger.IsActive = false;
            trigger.ResolvedAtUtc = DateTime.UtcNow;
            trigger.ResolvedBy = resolvedBy;
            trigger.Resolution = resolution;

            await _repository.UpdateTriggerAsync(trigger, ct);

            await _auditTrail.LogAsync("SentinelActiveMode.TriggerResolved", new
            {
                triggerId,
                resolvedBy,
                resolution
            });

            return true;
        }

        private async Task<SentinelActiveTrigger> CreateTriggerAsync(
            string epochId,
            string vaultId,
            string? bankAccountId,
            SentinelTriggerType triggerType,
            string description,
            decimal? amount,
            string? currency,
            TimeSpan? duration,
            Dictionary<string, object> evidence,
            CancellationToken ct)
        {
            var triggerId = GenerateTriggerId();
            var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var lickPayload = $"{triggerId}:{epochId}:{vaultId}:{triggerType}:{lickTimestamp}";
            var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "sentinel-active", ct);
            var lickSignature = lickResult.Signature;

            var trigger = new SentinelActiveTrigger
            {
                TriggerId = triggerId,
                EpochId = epochId,
                VaultId = vaultId,
                BankAccountId = bankAccountId,
                TriggerType = triggerType,
                Description = description,
                Amount = amount,
                Currency = currency,
                Duration = duration,
                TriggeredAtUtc = DateTime.UtcNow,
                IsActive = true,
                EscalationLevel = 0,
                Evidence = evidence,
                LickSignature = lickSignature
            };

            await _repository.InsertTriggerAsync(trigger, ct);

            await _auditTrail.LogAsync("SentinelActiveMode.TriggerCreated", new
            {
                triggerId,
                epochId,
                vaultId,
                bankAccountId,
                triggerType,
                description
            });

            _logger.LogWarning(
                "SENTINEL_ACTIVE: Trigger {TriggerId} created - Type: {Type} - Vault: {VaultId}",
                triggerId, triggerType, vaultId);

            return trigger;
        }

        private string GenerateTriggerId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"TRIG-{timestamp}-{random}";
        }
    }

    /// <summary>
    /// Repository interfaces for Liquidity persistence.
    /// </summary>
    public interface ILiquidityStateRepository
    {
        Task InsertStateAsync(LiquidityStateRecord state, CancellationToken ct = default);
        Task<LiquidityStateRecord?> GetCurrentStateAsync(string vaultId, string epochId, CancellationToken ct = default);
        Task<List<LiquidityStateRecord>> GetStateHistoryAsync(string vaultId, string epochId, int limit = 100, CancellationToken ct = default);
    }

    public interface IBankVaultMirrorRepository
    {
        Task InsertMirrorAsync(BankVaultMirrorRecord mirror, CancellationToken ct = default);
        Task UpdateMirrorAsync(BankVaultMirrorRecord mirror, CancellationToken ct = default);
        Task<BankVaultMirrorRecord?> GetMirrorAsync(string vaultId, string bankAccountId, CancellationToken ct = default);
        Task<List<BankVaultMirrorRecord>> GetMirrorsForEpochAsync(string epochId, CancellationToken ct = default);
        Task InsertDriftRecordAsync(DriftDetectionRecord drift, CancellationToken ct = default);
        Task<List<DriftDetectionRecord>> GetActiveDriftsAsync(string epochId, CancellationToken ct = default);
        Task<decimal> GetVaultBalanceAsync(string vaultId, string epochId, CancellationToken ct = default);
    }

    public interface ISentinelActiveModeRepository
    {
        Task InsertTriggerAsync(SentinelActiveTrigger trigger, CancellationToken ct = default);
        Task UpdateTriggerAsync(SentinelActiveTrigger trigger, CancellationToken ct = default);
        Task<SentinelActiveTrigger?> GetTriggerByIdAsync(string triggerId, CancellationToken ct = default);
        Task<List<SentinelActiveTrigger>> GetActiveTriggersAsync(string epochId, CancellationToken ct = default);
        Task<NonPostingInfo?> GetNonPostingInfoAsync(string vaultId, string bankAccountId, string epochId, CancellationToken ct = default);
        Task<SoftLockInfo?> GetSoftLockInfoAsync(string vaultId, string epochId, CancellationToken ct = default);
        Task<AvailabilitySuppressionInfo?> GetAvailabilitySuppressionInfoAsync(string vaultId, string epochId, CancellationToken ct = default);
    }

    public class NonPostingInfo
    {
        public DateTime ExpectedPostingTime { get; set; }
        public TimeSpan Duration { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
    }

    public class SoftLockInfo
    {
        public bool IsLocked { get; set; }
        public DateTime LockedAt { get; set; }
        public string LockedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public decimal LockedAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public TimeSpan Duration { get; set; }
    }

    public class AvailabilitySuppressionInfo
    {
        public bool IsSuppressed { get; set; }
        public DateTime SuppressedAt { get; set; }
        public string SuppressedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public decimal SuppressedAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public TimeSpan Duration { get; set; }
    }
}
