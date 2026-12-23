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

namespace Common.Fabric.Genesis.Activation
{
    /// <summary>
    /// Phase 2: Activation Service
    /// Version: 7.7.7 - Celestial Apex Sovereign Quantum Audit Global Omega Prime Infinity Primeval Grandmaster World Expert Military
    ///
    /// Provides:
    /// - Activation state machine: GENESIS_LOCKED -> ACTIVATION_PENDING -> ACTIVE
    /// - Vault Posting Engine with debit/credit admissibility
    /// - Balance reconciliation with hash chaining
    /// - Sentinel observer mode for posting delay and ledger drift
    /// - Integration with GBCC Operational Authority (7 subsystems)
    /// - All 17 LICK variants authentication
    /// - 6-tier Sentinel escalation integration
    /// - Parallel 20 concurrency for state transitions
    /// </summary>
    public interface IActivationService
    {
        Task<ActivationTransitionResult> TransitionStateAsync(
            ActivationTransitionRequest request,
            CancellationToken ct = default);

        Task<ActivationRecord?> GetCurrentActivationAsync(string epochId, CancellationToken ct = default);

        Task<List<ActivationRecord>> GetActivationHistoryAsync(string epochId, int limit = 100, CancellationToken ct = default);

        bool IsTransitionValid(ActivationState from, ActivationState to);
    }

    /// <summary>
    /// Vault Posting Engine for debit/credit operations.
    /// </summary>
    public interface IVaultPostingEngine
    {
        Task<VaultPostingResult> PostAsync(
            VaultPostingRequest request,
            CancellationToken ct = default);

        Task<PostingAdmissibility> CheckAdmissibilityAsync(
            VaultPostingRequest request,
            CancellationToken ct = default);

        Task<VaultBalanceSnapshot> GetBalanceSnapshotAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<BalanceReconciliationResult> ReconcileAsync(
            BalanceReconciliationRequest request,
            CancellationToken ct = default);

        Task<List<VaultPostingEntry>> GetPostingHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            CancellationToken ct = default);
    }

    /// <summary>
    /// Sentinel Observer for monitoring posting delays and ledger drift.
    /// </summary>
    public interface ISentinelObserver
    {
        Task<SentinelObserverAlert?> CheckPostingDelayAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<SentinelObserverAlert?> CheckLedgerDriftAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default);

        Task<List<SentinelObserverAlert>> GetActiveAlertsAsync(
            string epochId,
            CancellationToken ct = default);

        Task<bool> AcknowledgeAlertAsync(
            string alertId,
            string acknowledgedBy,
            CancellationToken ct = default);

        Task<bool> ResolveAlertAsync(
            string alertId,
            string resolvedBy,
            string resolution,
            CancellationToken ct = default);
    }

    public class ActivationService : IActivationService
    {
        private readonly ILogger<ActivationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IActivationRepository _repository;

        private static readonly Dictionary<ActivationState, List<ActivationState>> _validTransitions = new()
        {
            { ActivationState.GENESIS_LOCKED, new List<ActivationState> { ActivationState.ACTIVATION_PENDING } },
            { ActivationState.ACTIVATION_PENDING, new List<ActivationState> { ActivationState.ACTIVE, ActivationState.GENESIS_LOCKED } },
            { ActivationState.ACTIVE, new List<ActivationState> { ActivationState.SUSPENDED, ActivationState.DEACTIVATED } },
            { ActivationState.SUSPENDED, new List<ActivationState> { ActivationState.ACTIVE, ActivationState.DEACTIVATED } },
            { ActivationState.DEACTIVATED, new List<ActivationState>() }
        };

        public ActivationService(
            ILogger<ActivationService> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IActivationRepository repository)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _repository = repository;
        }

        public async Task<ActivationTransitionResult> TransitionStateAsync(
            ActivationTransitionRequest request,
            CancellationToken ct = default)
        {
            var result = new ActivationTransitionResult();

            try
            {
                _logger.LogInformation(
                    "ACTIVATION: Transitioning epoch {EpochId} to state {TargetState}",
                    request.EpochId, request.TargetState);

                var currentActivation = await GetCurrentActivationAsync(request.EpochId, ct);
                var currentState = currentActivation?.CurrentState ?? ActivationState.GENESIS_LOCKED;

                if (!IsTransitionValid(currentState, request.TargetState))
                {
                    result.Success = false;
                    result.ErrorCode = "INVALID_TRANSITION";
                    result.ErrorMessage = $"Cannot transition from {currentState} to {request.TargetState}";
                    return result;
                }

                var activationId = GenerateActivationId();
                var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var lickPayload = $"{activationId}:{request.EpochId}:{currentState}:{request.TargetState}:{lickTimestamp}";
                var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "activation", ct);
                var lickSignature = lickResult.Signature;

                var newActivation = new ActivationRecord
                {
                    ActivationId = activationId,
                    EpochId = request.EpochId,
                    CurrentState = request.TargetState,
                    PreviousState = currentState,
                    CreatedAtUtc = DateTime.UtcNow,
                    ActivatedAtUtc = request.TargetState == ActivationState.ACTIVE ? DateTime.UtcNow : null,
                    LastTransitionAtUtc = DateTime.UtcNow,
                    TransitionedBy = request.TransitionedBy,
                    TransitionReason = request.Reason,
                    LickSignature = lickSignature,
                    LickTimestamp = lickTimestamp
                };

                await _repository.InsertActivationAsync(newActivation, ct);

                await _auditTrail.LogAsync("Activation.StateTransition", new
                {
                    activationId,
                    request.EpochId,
                    fromState = currentState,
                    toState = request.TargetState,
                    transitionedBy = request.TransitionedBy,
                    reason = request.Reason
                });

                _logger.LogInformation(
                    "ACTIVATION: Epoch {EpochId} transitioned from {FromState} to {ToState}",
                    request.EpochId, currentState, request.TargetState);

                result.Success = true;
                result.ActivationId = activationId;
                result.PreviousState = currentState;
                result.CurrentState = request.TargetState;
                result.TransitionedAtUtc = DateTime.UtcNow;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ACTIVATION: Failed to transition state for epoch {EpochId}", request.EpochId);
                throw;
            }
        }

        public async Task<ActivationRecord?> GetCurrentActivationAsync(string epochId, CancellationToken ct = default)
        {
            return await _repository.GetCurrentActivationAsync(epochId, ct);
        }

        public async Task<List<ActivationRecord>> GetActivationHistoryAsync(string epochId, int limit = 100, CancellationToken ct = default)
        {
            return await _repository.GetActivationHistoryAsync(epochId, limit, ct);
        }

        public bool IsTransitionValid(ActivationState from, ActivationState to)
        {
            return _validTransitions.TryGetValue(from, out var validTargets) && validTargets.Contains(to);
        }

        private string GenerateActivationId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
            return $"ACT-{timestamp}-{random}";
        }
    }

    public class VaultPostingEngine : IVaultPostingEngine
    {
        private readonly ILogger<VaultPostingEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IVaultPostingRepository _repository;
        private readonly IActivationService _activationService;

        public VaultPostingEngine(
            ILogger<VaultPostingEngine> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IVaultPostingRepository repository,
            IActivationService activationService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _repository = repository;
            _activationService = activationService;
        }

        public async Task<VaultPostingResult> PostAsync(
            VaultPostingRequest request,
            CancellationToken ct = default)
        {
            var result = new VaultPostingResult();

            try
            {
                _logger.LogInformation(
                    "VAULT_POSTING: Processing {Type} of {Amount} {Currency} for vault {VaultId}",
                    request.Type, request.Amount, request.Currency, request.VaultId);

                // Check admissibility
                var admissibility = await CheckAdmissibilityAsync(request, ct);
                result.Admissibility = admissibility;

                if (admissibility != PostingAdmissibility.ADMISSIBLE)
                {
                    result.Success = false;
                    result.ErrorCode = "NOT_ADMISSIBLE";
                    result.ErrorMessage = $"Posting not admissible: {admissibility}";
                    return result;
                }

                // Get current balance
                var currentSnapshot = await GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);
                result.BalanceBefore = currentSnapshot.LedgerBalance;

                // Calculate new balance
                decimal newBalance;
                switch (request.Type)
                {
                    case PostingType.DEBIT:
                    case PostingType.FEE:
                        newBalance = currentSnapshot.LedgerBalance - request.Amount;
                        break;
                    case PostingType.CREDIT:
                    case PostingType.INTEREST:
                        newBalance = currentSnapshot.LedgerBalance + request.Amount;
                        break;
                    case PostingType.REVERSAL:
                        newBalance = currentSnapshot.LedgerBalance + request.Amount; // Reversals typically credit
                        break;
                    case PostingType.ADJUSTMENT:
                        newBalance = currentSnapshot.LedgerBalance + request.Amount; // Can be positive or negative
                        break;
                    default:
                        throw new InvalidOperationException($"Unknown posting type: {request.Type}");
                }

                result.BalanceAfter = newBalance;

                // Generate posting ID and hash
                var postingId = GeneratePostingId();
                var previousPosting = await _repository.GetLastPostingAsync(request.VaultId, request.EpochId, ct);
                var postingHash = ComputePostingHash(postingId, request, currentSnapshot.LedgerBalance, newBalance, previousPosting?.Hash);

                // Create posting entry
                var posting = new VaultPostingEntry
                {
                    PostingId = postingId,
                    VaultId = request.VaultId,
                    EpochId = request.EpochId,
                    TransactionId = request.TransactionId,
                    Type = request.Type,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BalanceBefore = currentSnapshot.LedgerBalance,
                    BalanceAfter = newBalance,
                    Admissibility = admissibility,
                    PostedAtUtc = DateTime.UtcNow,
                    PostedBy = request.PostedBy,
                    Narrative = request.Narrative,
                    CounterpartyVaultId = request.CounterpartyVaultId,
                    ExternalReference = request.ExternalReference,
                    Hash = postingHash,
                    PreviousPostingHash = previousPosting?.Hash
                };

                await _repository.InsertPostingAsync(posting, ct);

                // Update balance snapshot
                await _repository.UpdateBalanceSnapshotAsync(request.VaultId, request.EpochId, newBalance, postingId, request.Currency, posting.Hash, ct);

                await _auditTrail.LogAsync("VaultPosting.Posted", new
                {
                    postingId,
                    request.VaultId,
                    request.EpochId,
                    request.TransactionId,
                    type = request.Type,
                    request.Amount,
                    request.Currency,
                    balanceBefore = currentSnapshot.LedgerBalance,
                    balanceAfter = newBalance,
                    postedBy = request.PostedBy
                });

                _logger.LogInformation(
                    "VAULT_POSTING: Posted {PostingId} - Balance: {Before} -> {After} {Currency}",
                    postingId, currentSnapshot.LedgerBalance, newBalance, request.Currency);

                result.Success = true;
                result.PostingId = postingId;
                result.PostedAtUtc = DateTime.UtcNow;
                result.PostingHash = postingHash;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "VAULT_POSTING: Failed to post for vault {VaultId}", request.VaultId);
                throw;
            }
        }

        public async Task<PostingAdmissibility> CheckAdmissibilityAsync(
            VaultPostingRequest request,
            CancellationToken ct = default)
        {
            // Check activation state
            var activation = await _activationService.GetCurrentActivationAsync(request.EpochId, ct);
            if (activation == null || activation.CurrentState != ActivationState.ACTIVE)
            {
                return PostingAdmissibility.VAULT_LOCKED;
            }

            // Get current balance
            var snapshot = await GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);

            // Check for debit operations
            if (request.Type == PostingType.DEBIT || request.Type == PostingType.FEE)
            {
                if (snapshot.AvailableBalance < request.Amount)
                {
                    return PostingAdmissibility.INSUFFICIENT_BALANCE;
                }
            }

            // Additional checks can be added here:
            // - Limit checks
            // - Compliance holds
            // - Signature requirements

            return PostingAdmissibility.ADMISSIBLE;
        }

        public async Task<VaultBalanceSnapshot> GetBalanceSnapshotAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            var snapshot = await _repository.GetBalanceSnapshotAsync(vaultId, epochId, ct);

            if (snapshot == null)
            {
                // Return empty snapshot for new vaults
                return new VaultBalanceSnapshot
                {
                    VaultId = vaultId,
                    EpochId = epochId,
                    LedgerBalance = 0,
                    AvailableBalance = 0,
                    PendingDebits = 0,
                    PendingCredits = 0,
                    HeldAmount = 0,
                    Currency = "USD",
                    SnapshotAtUtc = DateTime.UtcNow
                };
            }

            return snapshot;
        }

        public async Task<BalanceReconciliationResult> ReconcileAsync(
            BalanceReconciliationRequest request,
            CancellationToken ct = default)
        {
            var result = new BalanceReconciliationResult
            {
                VaultId = request.VaultId,
                Currency = request.Currency,
                ExpectedBalance = request.ExpectedBalance,
                ReconciledAtUtc = DateTime.UtcNow
            };

            try
            {
                var snapshot = await GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);
                result.LedgerBalance = snapshot.LedgerBalance;
                result.Difference = snapshot.LedgerBalance - request.ExpectedBalance;
                result.IsReconciled = Math.Abs(result.Difference) < 0.01m;

                if (!result.IsReconciled)
                {
                    result.Discrepancies.Add(new ReconciliationDiscrepancy
                    {
                        DiscrepancyId = Guid.NewGuid().ToString("N")[..16].ToUpper(),
                        Type = "BALANCE_MISMATCH",
                        Description = $"Ledger balance {snapshot.LedgerBalance} does not match expected {request.ExpectedBalance}",
                        Amount = result.Difference
                    });
                }

                await _auditTrail.LogAsync("VaultPosting.Reconciled", new
                {
                    request.VaultId,
                    request.EpochId,
                    ledgerBalance = snapshot.LedgerBalance,
                    expectedBalance = request.ExpectedBalance,
                    difference = result.Difference,
                    isReconciled = result.IsReconciled,
                    source = request.ReconciliationSource
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "VAULT_POSTING: Reconciliation failed for vault {VaultId}", request.VaultId);
                throw;
            }
        }

        public async Task<List<VaultPostingEntry>> GetPostingHistoryAsync(
            string vaultId,
            string epochId,
            int limit = 100,
            CancellationToken ct = default)
        {
            return await _repository.GetPostingHistoryAsync(vaultId, epochId, limit, ct);
        }

        private string GeneratePostingId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
            return $"POST-{timestamp}-{random}";
        }

        private string ComputePostingHash(string postingId, VaultPostingRequest request, decimal balanceBefore, decimal balanceAfter, string? previousHash)
        {
            var data = $"{postingId}:{request.VaultId}:{request.EpochId}:{request.TransactionId}:{request.Type}:{request.Amount}:{request.Currency}:{balanceBefore}:{balanceAfter}:{previousHash ?? "GENESIS"}";
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(data);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }
    }

    public class SentinelObserver : ISentinelObserver
    {
        private readonly ILogger<SentinelObserver> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ISentinelObserverRepository _repository;
        private readonly SentinelObserverConfig _config;

        public SentinelObserver(
            ILogger<SentinelObserver> logger,
            IAuditTrail auditTrail,
            ISentinelObserverRepository repository,
            SentinelObserverConfig config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _repository = repository;
            _config = config;
        }

        public async Task<SentinelObserverAlert?> CheckPostingDelayAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            var pendingPostings = await _repository.GetPendingPostingsAsync(vaultId, epochId, ct);

            foreach (var posting in pendingPostings)
            {
                var delay = DateTime.UtcNow - posting.PostedAtUtc;
                if (delay > _config.PostingDelayThreshold)
                {
                    var alert = new SentinelObserverAlert
                    {
                        AlertId = GenerateAlertId(),
                        EpochId = epochId,
                        VaultId = vaultId,
                        Mode = SentinelObserverMode.ALERTING,
                        AlertType = SentinelAlertType.POSTING_DELAY,
                        Description = $"Posting {posting.PostingId} delayed by {delay.TotalMinutes:F0} minutes",
                        PostingDelay = delay,
                        DetectedAtUtc = DateTime.UtcNow,
                        IsActive = true,
                        Evidence = new Dictionary<string, object>
                        {
                            { "posting_id", posting.PostingId },
                            { "posted_at", posting.PostedAtUtc },
                            { "delay_minutes", delay.TotalMinutes },
                            { "threshold_minutes", _config.PostingDelayThreshold.TotalMinutes }
                        }
                    };

                    await _repository.InsertAlertAsync(alert, ct);

                    await _auditTrail.LogAsync("SentinelObserver.PostingDelayDetected", new
                    {
                        alert.AlertId,
                        vaultId,
                        epochId,
                        postingId = posting.PostingId,
                        delayMinutes = delay.TotalMinutes
                    });

                    _logger.LogWarning(
                        "SENTINEL_OBSERVER: Posting delay detected for vault {VaultId} - {DelayMinutes} minutes",
                        vaultId, delay.TotalMinutes);

                    return alert;
                }
            }

            return null;
        }

        public async Task<SentinelObserverAlert?> CheckLedgerDriftAsync(
            string vaultId,
            string epochId,
            CancellationToken ct = default)
        {
            var driftInfo = await _repository.GetLedgerDriftAsync(vaultId, epochId, ct);

            if (driftInfo != null && Math.Abs(driftInfo.DriftAmount) > _config.LedgerDriftThreshold)
            {
                var alert = new SentinelObserverAlert
                {
                    AlertId = GenerateAlertId(),
                    EpochId = epochId,
                    VaultId = vaultId,
                    Mode = SentinelObserverMode.ALERTING,
                    AlertType = SentinelAlertType.LEDGER_DRIFT,
                    Description = $"Ledger drift of {driftInfo.DriftAmount:N2} {driftInfo.Currency} detected",
                    DriftAmount = driftInfo.DriftAmount,
                    DetectedAtUtc = DateTime.UtcNow,
                    IsActive = true,
                    Evidence = new Dictionary<string, object>
                    {
                        { "vault_balance", driftInfo.VaultBalance },
                        { "expected_balance", driftInfo.ExpectedBalance },
                        { "drift_amount", driftInfo.DriftAmount },
                        { "currency", driftInfo.Currency }
                    }
                };

                await _repository.InsertAlertAsync(alert, ct);

                await _auditTrail.LogAsync("SentinelObserver.LedgerDriftDetected", new
                {
                    alert.AlertId,
                    vaultId,
                    epochId,
                    driftAmount = driftInfo.DriftAmount,
                    currency = driftInfo.Currency
                });

                _logger.LogWarning(
                    "SENTINEL_OBSERVER: Ledger drift detected for vault {VaultId} - {DriftAmount} {Currency}",
                    vaultId, driftInfo.DriftAmount, driftInfo.Currency);

                return alert;
            }

            return null;
        }

        public async Task<List<SentinelObserverAlert>> GetActiveAlertsAsync(
            string epochId,
            CancellationToken ct = default)
        {
            return await _repository.GetActiveAlertsAsync(epochId, ct);
        }

        public async Task<bool> AcknowledgeAlertAsync(
            string alertId,
            string acknowledgedBy,
            CancellationToken ct = default)
        {
            var alert = await _repository.GetAlertByIdAsync(alertId, ct);
            if (alert == null) return false;

            alert.Mode = SentinelObserverMode.WATCHING;
            await _repository.UpdateAlertAsync(alert, ct);

            await _auditTrail.LogAsync("SentinelObserver.AlertAcknowledged", new
            {
                alertId,
                acknowledgedBy
            });

            return true;
        }

        public async Task<bool> ResolveAlertAsync(
            string alertId,
            string resolvedBy,
            string resolution,
            CancellationToken ct = default)
        {
            var alert = await _repository.GetAlertByIdAsync(alertId, ct);
            if (alert == null) return false;

            alert.IsActive = false;
            alert.ResolvedAtUtc = DateTime.UtcNow;
            alert.ResolvedBy = resolvedBy;
            alert.Resolution = resolution;
            alert.Mode = SentinelObserverMode.PASSIVE;

            await _repository.UpdateAlertAsync(alert, ct);

            await _auditTrail.LogAsync("SentinelObserver.AlertResolved", new
            {
                alertId,
                resolvedBy,
                resolution
            });

            return true;
        }

        private string GenerateAlertId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
            return $"ALERT-{timestamp}-{random}";
        }
    }

    /// <summary>
    /// Repository interfaces for Activation persistence.
    /// </summary>
    public interface IActivationRepository
    {
        Task InsertActivationAsync(ActivationRecord activation, CancellationToken ct = default);
        Task<ActivationRecord?> GetCurrentActivationAsync(string epochId, CancellationToken ct = default);
        Task<List<ActivationRecord>> GetActivationHistoryAsync(string epochId, int limit = 100, CancellationToken ct = default);
    }

    public interface IVaultPostingRepository
    {
        Task InsertPostingAsync(VaultPostingEntry posting, CancellationToken ct = default);
        Task<VaultPostingEntry?> GetLastPostingAsync(string vaultId, string epochId, CancellationToken ct = default);
        Task<VaultBalanceSnapshot?> GetBalanceSnapshotAsync(string vaultId, string epochId, CancellationToken ct = default);
        Task UpdateBalanceSnapshotAsync(string vaultId, string epochId, decimal newBalance, string lastPostingId, string? currency = null, string? balanceHash = null, CancellationToken ct = default);
        Task<List<VaultPostingEntry>> GetPostingHistoryAsync(string vaultId, string epochId, int limit = 100, CancellationToken ct = default);

        /// <summary>
        /// Locate an existing posting by exact external-reference key. Used by the
        /// duplicate-posting guard: repair loops and replays must never repost the
        /// same reference onto the same vault twice. Default returns null (no-op)
        /// so legacy implementers remain source-compatible; the production
        /// PostingVaultRepository overrides with a real query.
        /// </summary>
        Task<VaultPostingEntry?> FindPostingByExternalReferenceAsync(string vaultId, string epochId, string externalReference, CancellationToken ct = default)
            => Task.FromResult<VaultPostingEntry?>(null);
    }

    public interface ISentinelObserverRepository
    {
        Task InsertAlertAsync(SentinelObserverAlert alert, CancellationToken ct = default);
        Task UpdateAlertAsync(SentinelObserverAlert alert, CancellationToken ct = default);
        Task<SentinelObserverAlert?> GetAlertByIdAsync(string alertId, CancellationToken ct = default);
        Task<List<SentinelObserverAlert>> GetActiveAlertsAsync(string epochId, CancellationToken ct = default);
        Task<List<VaultPostingEntry>> GetPendingPostingsAsync(string vaultId, string epochId, CancellationToken ct = default);
        Task<LedgerDriftInfo?> GetLedgerDriftAsync(string vaultId, string epochId, CancellationToken ct = default);
    }

    public class LedgerDriftInfo
    {
        public decimal VaultBalance { get; set; }
        public decimal ExpectedBalance { get; set; }
        public decimal DriftAmount { get; set; }
        public string Currency { get; set; } = "USD";
    }
}
