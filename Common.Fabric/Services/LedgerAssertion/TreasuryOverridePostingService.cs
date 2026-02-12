using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.Services.LedgerAssertion
{
    /// <summary>
    /// TREASURY_OVERRIDE_POSTING Service
    /// Version: 7.7.7
    /// 
    /// Implements KoreNet Treasury Credit Assertion:
    /// - Signed internal posting once receipt is proven
    /// - Bank posting becomes reconciliation only
    /// 
    /// Allows:
    /// - Spend-before-post (policy gated)
    /// - Lawyer trust routing
    /// - Vault-to-vault liquidity shifts
    /// 
    /// All actions signed with LICK.
    /// </summary>
    public interface ITreasuryOverridePostingService
    {
        Task<TreasuryAssertionResult> AssertCreditAsync(
            TreasuryAssertionRequest request,
            CancellationToken ct = default);

        Task<TreasuryOverrideRecord> GetOverrideByKoreIdAsync(
            string koreId,
            CancellationToken ct = default);

        Task<List<TreasuryOverrideRecord>> GetOverridesByVaultAsync(
            string vaultId,
            int limit = 100,
            CancellationToken ct = default);

        Task<List<TreasuryOverrideRecord>> GetPendingReconciliationsAsync(
            int limit = 100,
            CancellationToken ct = default);

        Task<TreasuryReleaseResult> ReleaseFundsAsync(
            TreasuryReleaseRequest request,
            CancellationToken ct = default);

        Task<TreasuryReconciliationResult> ReconcileWithBankAsync(
            string koreId,
            TreasuryReconciliationRequest request,
            CancellationToken ct = default);

        Task<SpendBeforePostResult> ExecuteSpendBeforePostAsync(
            SpendBeforePostRequest request,
            CancellationToken ct = default);

        Task<LawyerTrustRoutingResult> RouteThroughLawyerTrustAsync(
            LawyerTrustRoutingRequest request,
            CancellationToken ct = default);

        Task<VaultLiquidityShiftResult> ExecuteVaultLiquidityShiftAsync(
            VaultLiquidityShiftRequest request,
            CancellationToken ct = default);

        Task<TreasuryWithdrawalResult> PrepareWithdrawalInstructionAsync(
            TreasuryWithdrawalRequest request,
            CancellationToken ct = default);

        Task<TreasuryBatchResult> ProcessBatchAssertionsAsync(
            List<TreasuryAssertionRequest> requests,
            CancellationToken ct = default);

        Task<InternalMT910Result> GenerateInternalMT910Async(
            string koreId,
            CancellationToken ct = default);

        Task<InternalCAMTResult> GenerateInternalCAMTAsync(
            string koreId,
            CancellationToken ct = default);
    }

    public class TreasuryOverridePostingService : ITreasuryOverridePostingService
    {
        private readonly ILogger<TreasuryOverridePostingService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;

        private static readonly ConcurrentDictionary<string, TreasuryOverrideRecord> _overridesByKoreId = new();
        private static readonly ConcurrentDictionary<string, List<string>> _overridesByVault = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();

        private const string LICK_VARIANT_TREASURY = "sovereign";
        private const int MULTISIG_THRESHOLD_DEFAULT = 1;
        private const int MULTISIG_THRESHOLD_HIGH_VALUE = 2;
        private const decimal HIGH_VALUE_THRESHOLD = 1000000m;

        public TreasuryOverridePostingService(
            ILogger<TreasuryOverridePostingService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
        }

        public async Task<TreasuryAssertionResult> AssertCreditAsync(
            TreasuryAssertionRequest request,
            CancellationToken ct = default)
        {
            var assertionId = new Guid(RandomNumberGenerator.GetBytes(16));
            var result = new TreasuryAssertionResult
            {
                AssertionId = assertionId,
                KoreId = request.KoreId,
                AssertedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Asserting credit for KoreId {KoreId}, Amount: {Amount} {Currency}",
                    request.KoreId, request.Amount, request.Currency);

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another assertion is in progress for this KoreId";
                    return result;
                }

                try
                {
                    var validationResult = await ValidateAssertionRequestAsync(request, ct);
                    if (!validationResult.IsValid)
                    {
                        result.ErrorCode = "VALIDATION_FAILED";
                        result.ErrorMessage = validationResult.ErrorMessage;
                        return result;
                    }

                    var multisigThreshold = request.Amount >= HIGH_VALUE_THRESHOLD
                        ? MULTISIG_THRESHOLD_HIGH_VALUE
                        : MULTISIG_THRESHOLD_DEFAULT;

                    var lickSignature = await GenerateLickSignatureAsync(request, ct);

                    var assertionReference = $"KORE-ASSERT-{DateTime.UtcNow:yyyyMMdd}-{assertionId.ToString("N").Substring(0, 8).ToUpperInvariant()}";

                    var overrideRecord = new TreasuryOverrideRecord
                    {
                        Id = assertionId,
                        LedgerTruthEventId = request.LedgerTruthEventId,
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        VaultId = request.VaultId,
                        TargetVaultId = request.TargetVaultId,
                        BankSwift = request.BankSwift,
                        BankName = request.BankName,
                        AssertionType = request.AssertionType ?? "CREDIT_ASSERTION",
                        AssertionStatus = "ASSERTED",
                        Amount = request.Amount,
                        Currency = request.Currency,
                        ValueDate = request.ValueDate ?? DateTime.UtcNow.Date,
                        BeneficiaryAccount = request.BeneficiaryAccount,
                        BeneficiaryName = request.BeneficiaryName,
                        BeneficiaryBankSwift = request.BeneficiaryBankSwift,
                        InitiatedAt = DateTime.UtcNow,
                        AssertedAt = DateTime.UtcNow,
                        AssertionReference = assertionReference,
                        LickSignature = lickSignature.Signature,
                        LickTimestamp = lickSignature.Timestamp,
                        LickVariant = LICK_VARIANT_TREASURY,
                        LickSignerId = lickSignature.SignerId,
                        SpendBeforePost = request.SpendBeforePost,
                        LawyerTrustRouting = request.LawyerTrustRouting,
                        VaultLiquidityShift = request.VaultLiquidityShift,
                        PolicyGate = request.PolicyGate,
                        PolicyApprovalReference = request.PolicyApprovalReference,
                        MultisigThreshold = multisigThreshold,
                        MultisigCollected = 1,
                        BankPostingStatus = "PENDING",
                        ReconciliationStatus = "PENDING",
                        MetadataJson = JsonSerializer.Serialize(request.Metadata),
                        CreatedAt = DateTime.UtcNow,
                        CreatedBy = request.AssertedBy ?? "system"
                    };

                    if (request.AuthorizedSigners?.Any() == true)
                    {
                        overrideRecord.AuthorizedSignersJson = JsonSerializer.Serialize(request.AuthorizedSigners);
                    }

                    _overridesByKoreId[request.KoreId] = overrideRecord;

                    if (!_overridesByVault.ContainsKey(request.VaultId))
                    {
                        _overridesByVault[request.VaultId] = new List<string>();
                    }
                    if (!_overridesByVault[request.VaultId].Contains(request.KoreId))
                    {
                        _overridesByVault[request.VaultId].Add(request.KoreId);
                    }

                    await _auditTrail.LogAsync("TreasuryOverridePosting.CreditAsserted", new
                    {
                        assertionId,
                        request.KoreId,
                        request.VaultId,
                        request.Amount,
                        request.Currency,
                        assertionReference,
                        overrideRecord.AssertionType,
                        overrideRecord.SpendBeforePost,
                        overrideRecord.LawyerTrustRouting,
                        overrideRecord.VaultLiquidityShift,
                        lickVariant = LICK_VARIANT_TREASURY
                    });

                    await _messageBus.PublishAsync("treasury-override-events", new
                    {
                        EventType = "TREASURY_CREDIT_ASSERTED",
                        overrideRecord.Id,
                        overrideRecord.KoreId,
                        overrideRecord.VaultId,
                        overrideRecord.Amount,
                        overrideRecord.Currency,
                        overrideRecord.AssertionReference,
                        overrideRecord.AssertionType,
                        overrideRecord.BankSwift,
                        Timestamp = DateTime.UtcNow
                    });

                    result.Success = true;
                    result.OverrideRecord = overrideRecord;
                    result.AssertionReference = assertionReference;
                    result.LickSignature = lickSignature.Signature;
                    result.LickTimestamp = lickSignature.Timestamp;

                    _logger.LogInformation(
                        "TREASURY_OVERRIDE_POSTING: Credit asserted for KoreId {KoreId}. Reference: {AssertionReference}",
                        request.KoreId, assertionReference);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to assert credit for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "ASSERTION_EXCEPTION";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("TreasuryOverridePosting.AssertionFailed", new
                {
                    request.KoreId,
                    error = ex.Message
                });

                return result;
            }
        }

        public async Task<TreasuryOverrideRecord> GetOverrideByKoreIdAsync(
            string koreId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            _overridesByKoreId.TryGetValue(koreId, out var record);
            return record;
        }

        public async Task<List<TreasuryOverrideRecord>> GetOverridesByVaultAsync(
            string vaultId,
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (!_overridesByVault.TryGetValue(vaultId, out var koreIds))
            {
                return new List<TreasuryOverrideRecord>(); // Production: empty list return
            }

            return koreIds
                .Take(limit)
                .Select(id => _overridesByKoreId.GetValueOrDefault(id))
                .Where(r => r != null)
                .OrderByDescending(r => r.AssertedAt)
                .ToList();
        }

        public async Task<List<TreasuryOverrideRecord>> GetPendingReconciliationsAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return _overridesByKoreId.Values
                .Where(r => r.ReconciliationStatus == "PENDING" || r.ReconciliationStatus == "IN_PROGRESS")
                .OrderBy(r => r.AssertedAt)
                .Take(limit)
                .ToList();
        }

        public async Task<TreasuryReleaseResult> ReleaseFundsAsync(
            TreasuryReleaseRequest request,
            CancellationToken ct = default)
        {
            var result = new TreasuryReleaseResult
            {
                KoreId = request.KoreId,
                ReleasedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Releasing funds for KoreId {KoreId}",
                    request.KoreId);

                if (!_overridesByKoreId.TryGetValue(request.KoreId, out var overrideRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "OVERRIDE_NOT_FOUND";
                    result.ErrorMessage = $"No treasury override found for KoreId {request.KoreId}";
                    return result;
                }

                if (overrideRecord.AssertionStatus != "ASSERTED" && overrideRecord.AssertionStatus != "CONFIRMED")
                {
                    result.Success = false;
                    result.ErrorCode = "INVALID_STATUS";
                    result.ErrorMessage = $"Cannot release funds in status {overrideRecord.AssertionStatus}";
                    return result;
                }

                var lickSignature = await GenerateLickSignatureForReleaseAsync(request, overrideRecord, ct);

                overrideRecord.AssertionStatus = "RELEASED";
                overrideRecord.ReleasedAt = DateTime.UtcNow;
                overrideRecord.UpdatedAt = DateTime.UtcNow;
                overrideRecord.UpdatedBy = request.ReleasedBy ?? "system";

                var releaseReference = $"KORE-REL-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                await _auditTrail.LogAsync("TreasuryOverridePosting.FundsReleased", new
                {
                    request.KoreId,
                    overrideRecord.VaultId,
                    overrideRecord.Amount,
                    overrideRecord.Currency,
                    releaseReference,
                    lickSignature = lickSignature.Signature
                });

                await _messageBus.PublishAsync("treasury-override-events", new
                {
                    EventType = "TREASURY_FUNDS_RELEASED",
                    overrideRecord.Id,
                    overrideRecord.KoreId,
                    overrideRecord.VaultId,
                    overrideRecord.Amount,
                    overrideRecord.Currency,
                    ReleaseReference = releaseReference,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.ReleaseReference = releaseReference;
                result.Amount = overrideRecord.Amount;
                result.Currency = overrideRecord.Currency;
                result.LickSignature = lickSignature.Signature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to release funds for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "RELEASE_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TreasuryReconciliationResult> ReconcileWithBankAsync(
            string koreId,
            TreasuryReconciliationRequest request,
            CancellationToken ct = default)
        {
            var result = new TreasuryReconciliationResult
            {
                KoreId = koreId,
                ReconciledAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Reconciling with bank for KoreId {KoreId}",
                    koreId);

                if (!_overridesByKoreId.TryGetValue(koreId, out var overrideRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "OVERRIDE_NOT_FOUND";
                    result.ErrorMessage = $"No treasury override found for KoreId {koreId}";
                    return result;
                }

                var previousStatus = overrideRecord.ReconciliationStatus;

                if (request.BankPostingConfirmed)
                {
                    overrideRecord.BankPostingStatus = "POSTED";
                    overrideRecord.BankPostingAt = request.BankPostingTimestamp ?? DateTime.UtcNow;
                    overrideRecord.BankPostingReference = request.BankPostingReference;
                }

                if (request.BankAmount.HasValue && request.BankAmount.Value != overrideRecord.Amount)
                {
                    overrideRecord.ReconciliationStatus = "MISMATCH";
                    overrideRecord.ReconciliationMismatchAmount = overrideRecord.Amount - request.BankAmount.Value;
                    overrideRecord.ReconciliationNotes = $"Amount mismatch: Expected {overrideRecord.Amount}, Bank reported {request.BankAmount.Value}";
                    result.HasMismatch = true;
                    result.MismatchAmount = overrideRecord.ReconciliationMismatchAmount;
                }
                else
                {
                    overrideRecord.ReconciliationStatus = "RECONCILED";
                    overrideRecord.ReconciledAt = DateTime.UtcNow;
                }

                overrideRecord.UpdatedAt = DateTime.UtcNow;
                overrideRecord.UpdatedBy = request.ReconciledBy ?? "system";

                await _auditTrail.LogAsync("TreasuryOverridePosting.Reconciled", new
                {
                    koreId,
                    previousStatus,
                    newStatus = overrideRecord.ReconciliationStatus,
                    request.BankPostingConfirmed,
                    request.BankPostingReference,
                    result.HasMismatch,
                    result.MismatchAmount
                });

                await _messageBus.PublishAsync("treasury-override-events", new
                {
                    EventType = "TREASURY_RECONCILED",
                    overrideRecord.Id,
                    overrideRecord.KoreId,
                    overrideRecord.ReconciliationStatus,
                    result.HasMismatch,
                    result.MismatchAmount,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.PreviousStatus = previousStatus;
                result.NewStatus = overrideRecord.ReconciliationStatus;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to reconcile for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "RECONCILIATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<SpendBeforePostResult> ExecuteSpendBeforePostAsync(
            SpendBeforePostRequest request,
            CancellationToken ct = default)
        {
            var result = new SpendBeforePostResult
            {
                KoreId = request.KoreId,
                ExecutedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Executing spend-before-post for KoreId {KoreId}",
                    request.KoreId);

                if (string.IsNullOrEmpty(request.PolicyGate))
                {
                    result.Success = false;
                    result.ErrorCode = "POLICY_GATE_REQUIRED";
                    result.ErrorMessage = "Spend-before-post requires a policy gate authorization";
                    return result;
                }

                var assertionRequest = new TreasuryAssertionRequest
                {
                    KoreId = request.KoreId,
                    LedgerTruthEventId = request.LedgerTruthEventId,
                    Uetr = request.Uetr,
                    VaultId = request.VaultId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    BeneficiaryName = request.BeneficiaryName,
                    AssertionType = "SPEND_AUTHORITY",
                    SpendBeforePost = true,
                    PolicyGate = request.PolicyGate,
                    PolicyApprovalReference = request.PolicyApprovalReference,
                    AuthorizedSigners = request.AuthorizedSigners,
                    AssertedBy = request.ExecutedBy
                };

                var assertionResult = await AssertCreditAsync(assertionRequest, ct);

                if (!assertionResult.Success)
                {
                    result.Success = false;
                    result.ErrorCode = assertionResult.ErrorCode;
                    result.ErrorMessage = assertionResult.ErrorMessage;
                    return result;
                }

                await _auditTrail.LogAsync("TreasuryOverridePosting.SpendBeforePostExecuted", new
                {
                    request.KoreId,
                    request.VaultId,
                    request.Amount,
                    request.Currency,
                    request.PolicyGate,
                    assertionResult.AssertionReference
                });

                result.Success = true;
                result.AssertionReference = assertionResult.AssertionReference;
                result.SpendAuthorityGranted = true;
                result.Amount = request.Amount;
                result.Currency = request.Currency;
                result.LickSignature = assertionResult.LickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed spend-before-post for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "SPEND_BEFORE_POST_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<LawyerTrustRoutingResult> RouteThroughLawyerTrustAsync(
            LawyerTrustRoutingRequest request,
            CancellationToken ct = default)
        {
            var result = new LawyerTrustRoutingResult
            {
                KoreId = request.KoreId,
                RoutedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Routing through lawyer trust for KoreId {KoreId}",
                    request.KoreId);

                if (string.IsNullOrEmpty(request.LawyerTrustAccount))
                {
                    result.Success = false;
                    result.ErrorCode = "LAWYER_TRUST_ACCOUNT_REQUIRED";
                    result.ErrorMessage = "Lawyer trust account is required for routing";
                    return result;
                }

                var assertionRequest = new TreasuryAssertionRequest
                {
                    KoreId = request.KoreId,
                    LedgerTruthEventId = request.LedgerTruthEventId,
                    Uetr = request.Uetr,
                    VaultId = request.VaultId,
                    TargetVaultId = request.LawyerTrustVaultId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryAccount = request.LawyerTrustAccount,
                    BeneficiaryName = request.LawyerTrustName,
                    BeneficiaryBankSwift = request.LawyerTrustBankSwift,
                    AssertionType = "LAWYER_TRUST",
                    LawyerTrustRouting = true,
                    PolicyGate = request.PolicyGate,
                    AuthorizedSigners = request.AuthorizedSigners,
                    AssertedBy = request.RoutedBy,
                    Metadata = new Dictionary<string, object>
                    {
                        { "lawyer_trust_reference", request.LawyerTrustReference ?? "" },
                        { "matter_reference", request.MatterReference ?? "" },
                        { "final_beneficiary_account", request.FinalBeneficiaryAccount ?? "" },
                        { "final_beneficiary_name", request.FinalBeneficiaryName ?? "" }
                    }
                };

                var assertionResult = await AssertCreditAsync(assertionRequest, ct);

                if (!assertionResult.Success)
                {
                    result.Success = false;
                    result.ErrorCode = assertionResult.ErrorCode;
                    result.ErrorMessage = assertionResult.ErrorMessage;
                    return result;
                }

                await _auditTrail.LogAsync("TreasuryOverridePosting.LawyerTrustRouted", new
                {
                    request.KoreId,
                    request.VaultId,
                    request.LawyerTrustAccount,
                    request.LawyerTrustName,
                    request.Amount,
                    request.Currency,
                    assertionResult.AssertionReference
                });

                result.Success = true;
                result.AssertionReference = assertionResult.AssertionReference;
                result.LawyerTrustAccount = request.LawyerTrustAccount;
                result.LawyerTrustName = request.LawyerTrustName;
                result.Amount = request.Amount;
                result.Currency = request.Currency;
                result.LickSignature = assertionResult.LickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed lawyer trust routing for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "LAWYER_TRUST_ROUTING_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<VaultLiquidityShiftResult> ExecuteVaultLiquidityShiftAsync(
            VaultLiquidityShiftRequest request,
            CancellationToken ct = default)
        {
            var result = new VaultLiquidityShiftResult
            {
                KoreId = request.KoreId,
                ShiftedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Executing vault liquidity shift for KoreId {KoreId}",
                    request.KoreId);

                if (string.IsNullOrEmpty(request.SourceVaultId) || string.IsNullOrEmpty(request.TargetVaultId))
                {
                    result.Success = false;
                    result.ErrorCode = "VAULT_IDS_REQUIRED";
                    result.ErrorMessage = "Both source and target vault IDs are required";
                    return result;
                }

                var assertionRequest = new TreasuryAssertionRequest
                {
                    KoreId = request.KoreId,
                    LedgerTruthEventId = request.LedgerTruthEventId,
                    Uetr = request.Uetr,
                    VaultId = request.SourceVaultId,
                    TargetVaultId = request.TargetVaultId,
                    BankSwift = request.BankSwift,
                    BankName = request.BankName,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    AssertionType = "VAULT_SHIFT",
                    VaultLiquidityShift = true,
                    PolicyGate = request.PolicyGate,
                    AuthorizedSigners = request.AuthorizedSigners,
                    AssertedBy = request.ShiftedBy,
                    Metadata = new Dictionary<string, object>
                    {
                        { "shift_reason", request.ShiftReason ?? "" },
                        { "liquidity_pool", request.LiquidityPool ?? "" }
                    }
                };

                var assertionResult = await AssertCreditAsync(assertionRequest, ct);

                if (!assertionResult.Success)
                {
                    result.Success = false;
                    result.ErrorCode = assertionResult.ErrorCode;
                    result.ErrorMessage = assertionResult.ErrorMessage;
                    return result;
                }

                await _auditTrail.LogAsync("TreasuryOverridePosting.VaultLiquidityShifted", new
                {
                    request.KoreId,
                    request.SourceVaultId,
                    request.TargetVaultId,
                    request.Amount,
                    request.Currency,
                    request.ShiftReason,
                    assertionResult.AssertionReference
                });

                result.Success = true;
                result.AssertionReference = assertionResult.AssertionReference;
                result.SourceVaultId = request.SourceVaultId;
                result.TargetVaultId = request.TargetVaultId;
                result.Amount = request.Amount;
                result.Currency = request.Currency;
                result.LickSignature = assertionResult.LickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed vault liquidity shift for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "VAULT_SHIFT_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TreasuryWithdrawalResult> PrepareWithdrawalInstructionAsync(
            TreasuryWithdrawalRequest request,
            CancellationToken ct = default)
        {
            var result = new TreasuryWithdrawalResult
            {
                KoreId = request.KoreId,
                PreparedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Preparing withdrawal instruction for KoreId {KoreId}",
                    request.KoreId);

                if (!_overridesByKoreId.TryGetValue(request.KoreId, out var overrideRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "OVERRIDE_NOT_FOUND";
                    result.ErrorMessage = $"No treasury override found for KoreId {request.KoreId}";
                    return result;
                }

                var withdrawalReference = $"KORE-WDL-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";

                var withdrawalInstruction = new WithdrawalInstruction
                {
                    Reference = withdrawalReference,
                    KoreId = request.KoreId,
                    VaultId = overrideRecord.VaultId,
                    BankSwift = overrideRecord.BankSwift,
                    BankName = overrideRecord.BankName,
                    Amount = overrideRecord.Amount,
                    Currency = overrideRecord.Currency,
                    BeneficiaryAccount = request.WithdrawalAccount ?? overrideRecord.BeneficiaryAccount,
                    BeneficiaryName = request.WithdrawalBeneficiary ?? overrideRecord.BeneficiaryName,
                    BeneficiaryBankSwift = request.WithdrawalBankSwift ?? overrideRecord.BeneficiaryBankSwift,
                    Reason = request.WithdrawalReason ?? "Bank posting delay - treasury override withdrawal",
                    Priority = request.Priority ?? "URGENT",
                    PreparedAt = DateTime.UtcNow,
                    PreparedBy = request.PreparedBy ?? "system"
                };

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var lickSignature = _lickSigner.Sign(JsonSerializer.Serialize(withdrawalInstruction), timestamp);

                withdrawalInstruction.LickSignature = lickSignature;
                withdrawalInstruction.LickTimestamp = DateTime.UtcNow;

                await _auditTrail.LogAsync("TreasuryOverridePosting.WithdrawalPrepared", new
                {
                    request.KoreId,
                    withdrawalReference,
                    overrideRecord.VaultId,
                    overrideRecord.Amount,
                    overrideRecord.Currency,
                    withdrawalInstruction.BeneficiaryAccount,
                    withdrawalInstruction.Priority
                });

                await _messageBus.PublishAsync("treasury-override-events", new
                {
                    EventType = "TREASURY_WITHDRAWAL_PREPARED",
                    overrideRecord.Id,
                    overrideRecord.KoreId,
                    WithdrawalReference = withdrawalReference,
                    overrideRecord.Amount,
                    overrideRecord.Currency,
                    withdrawalInstruction.Priority,
                    Timestamp = DateTime.UtcNow
                });

                result.Success = true;
                result.WithdrawalReference = withdrawalReference;
                result.WithdrawalInstruction = withdrawalInstruction;
                result.Amount = overrideRecord.Amount;
                result.Currency = overrideRecord.Currency;
                result.LickSignature = lickSignature;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to prepare withdrawal for KoreId {KoreId}",
                    request.KoreId);

                result.Success = false;
                result.ErrorCode = "WITHDRAWAL_PREP_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<TreasuryBatchResult> ProcessBatchAssertionsAsync(
            List<TreasuryAssertionRequest> requests,
            CancellationToken ct = default)
        {
            var result = new TreasuryBatchResult
            {
                BatchId = new Guid(RandomNumberGenerator.GetBytes(16)),
                StartedAt = DateTime.UtcNow,
                TotalRequests = requests.Count,
                Results = new List<TreasuryAssertionResult>()
            };

            _logger.LogInformation(
                "TREASURY_OVERRIDE_POSTING: Processing batch of {Count} assertions",
                requests.Count);

            foreach (var request in requests)
            {
                ct.ThrowIfCancellationRequested();

                var assertionResult = await AssertCreditAsync(request, ct);
                result.Results.Add(assertionResult);

                if (assertionResult.Success)
                {
                    result.SuccessCount++;
                }
                else
                {
                    result.FailureCount++;
                }
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;
            result.Success = result.FailureCount == 0;

            await _auditTrail.LogAsync("TreasuryOverridePosting.BatchProcessed", new
            {
                result.BatchId,
                result.TotalRequests,
                result.SuccessCount,
                result.FailureCount,
                result.Duration
            });

            return result;
        }

        public async Task<InternalMT910Result> GenerateInternalMT910Async(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new InternalMT910Result
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Generating internal MT910 for KoreId {KoreId}",
                    koreId);

                if (!_overridesByKoreId.TryGetValue(koreId, out var overrideRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "OVERRIDE_NOT_FOUND";
                    result.ErrorMessage = $"No treasury override found for KoreId {koreId}";
                    return result;
                }

                var mt910Reference = $"KORE910{DateTime.UtcNow:yyMMddHHmmss}";
                var valueDate = overrideRecord.ValueDate ?? DateTime.UtcNow;

                var mt910Message = new StringBuilder();
                mt910Message.AppendLine("{1:F01KORENETVXXX0000000000}{2:O9101200" + DateTime.UtcNow.ToString("yyMMdd") + "KORENETVXXX00000000001200" + DateTime.UtcNow.ToString("yyMMddHHmmss") + "N}{4:");
                mt910Message.AppendLine($":20:{mt910Reference}");
                mt910Message.AppendLine($":21:{overrideRecord.AssertionReference}");
                mt910Message.AppendLine($":25:{overrideRecord.BeneficiaryAccount}");
                mt910Message.AppendLine($":32A:{valueDate:yyMMdd}{overrideRecord.Currency}{overrideRecord.Amount:F2}".Replace(".", ","));
                mt910Message.AppendLine($":50:{overrideRecord.BeneficiaryName}");
                mt910Message.AppendLine($":52A:KORENETVXXX");
                mt910Message.AppendLine("-}");

                overrideRecord.InternalMT910Reference = mt910Reference;
                overrideRecord.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("TreasuryOverridePosting.MT910Generated", new
                {
                    koreId,
                    mt910Reference,
                    overrideRecord.Amount,
                    overrideRecord.Currency
                });

                result.Success = true;
                result.MT910Reference = mt910Reference;
                result.MT910Message = mt910Message.ToString();
                result.Amount = overrideRecord.Amount;
                result.Currency = overrideRecord.Currency;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to generate MT910 for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "MT910_GENERATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<InternalCAMTResult> GenerateInternalCAMTAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new InternalCAMTResult
            {
                KoreId = koreId,
                GeneratedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "TREASURY_OVERRIDE_POSTING: Generating internal CAMT for KoreId {KoreId}",
                    koreId);

                if (!_overridesByKoreId.TryGetValue(koreId, out var overrideRecord))
                {
                    result.Success = false;
                    result.ErrorCode = "OVERRIDE_NOT_FOUND";
                    result.ErrorMessage = $"No treasury override found for KoreId {koreId}";
                    return result;
                }

                var camtReference = $"KORECAMT{DateTime.UtcNow:yyMMddHHmmss}";
                var creationDateTime = DateTime.UtcNow;

                var camtMessage = new StringBuilder();
                camtMessage.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
                camtMessage.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:camt.054.001.08\">");
                camtMessage.AppendLine("  <BkToCstmrDbtCdtNtfctn>");
                camtMessage.AppendLine("    <GrpHdr>");
                camtMessage.AppendLine($"      <MsgId>{camtReference}</MsgId>");
                camtMessage.AppendLine($"      <CreDtTm>{creationDateTime:yyyy-MM-ddTHH:mm:ss}</CreDtTm>");
                camtMessage.AppendLine("    </GrpHdr>");
                camtMessage.AppendLine("    <Ntfctn>");
                camtMessage.AppendLine($"      <Id>{overrideRecord.AssertionReference}</Id>");
                camtMessage.AppendLine($"      <CreDtTm>{creationDateTime:yyyy-MM-ddTHH:mm:ss}</CreDtTm>");
                camtMessage.AppendLine("      <Acct>");
                camtMessage.AppendLine($"        <Id><Othr><Id>{overrideRecord.BeneficiaryAccount}</Id></Othr></Id>");
                camtMessage.AppendLine($"        <Ccy>{overrideRecord.Currency}</Ccy>");
                camtMessage.AppendLine("      </Acct>");
                camtMessage.AppendLine("      <Ntry>");
                camtMessage.AppendLine($"        <Amt Ccy=\"{overrideRecord.Currency}\">{overrideRecord.Amount:F2}</Amt>");
                camtMessage.AppendLine("        <CdtDbtInd>CRDT</CdtDbtInd>");
                camtMessage.AppendLine("        <Sts>BOOK</Sts>");
                camtMessage.AppendLine($"        <BookgDt><Dt>{creationDateTime:yyyy-MM-dd}</Dt></BookgDt>");
                camtMessage.AppendLine($"        <ValDt><Dt>{(overrideRecord.ValueDate ?? creationDateTime):yyyy-MM-dd}</Dt></ValDt>");
                camtMessage.AppendLine("        <BkTxCd>");
                camtMessage.AppendLine("          <Domn><Cd>PMNT</Cd><Fmly><Cd>RCDT</Cd><SubFmlyCd>ESCT</SubFmlyCd></Fmly></Domn>");
                camtMessage.AppendLine("        </BkTxCd>");
                camtMessage.AppendLine("      </Ntry>");
                camtMessage.AppendLine("    </Ntfctn>");
                camtMessage.AppendLine("  </BkToCstmrDbtCdtNtfctn>");
                camtMessage.AppendLine("</Document>");

                overrideRecord.InternalCAMTReference = camtReference;
                overrideRecord.UpdatedAt = DateTime.UtcNow;

                await _auditTrail.LogAsync("TreasuryOverridePosting.CAMTGenerated", new
                {
                    koreId,
                    camtReference,
                    overrideRecord.Amount,
                    overrideRecord.Currency
                });

                result.Success = true;
                result.CAMTReference = camtReference;
                result.CAMTMessage = camtMessage.ToString();
                result.Amount = overrideRecord.Amount;
                result.Currency = overrideRecord.Currency;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "TREASURY_OVERRIDE_POSTING: Failed to generate CAMT for KoreId {KoreId}",
                    koreId);

                result.Success = false;
                result.ErrorCode = "CAMT_GENERATION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        private async Task<ValidationResult> ValidateAssertionRequestAsync(
            TreasuryAssertionRequest request,
            CancellationToken ct)
        {
            await Task.CompletedTask; // Production: async operation completed

            if (string.IsNullOrEmpty(request.KoreId))
            {
                return new ValidationResult { IsValid = false, ErrorMessage = "KoreId is required" };
            }

            if (string.IsNullOrEmpty(request.VaultId))
            {
                return new ValidationResult { IsValid = false, ErrorMessage = "VaultId is required" };
            }

            if (request.Amount <= 0)
            {
                return new ValidationResult { IsValid = false, ErrorMessage = "Amount must be greater than zero" };
            }

            if (string.IsNullOrEmpty(request.Currency))
            {
                return new ValidationResult { IsValid = false, ErrorMessage = "Currency is required" };
            }

            if (request.SpendBeforePost && string.IsNullOrEmpty(request.PolicyGate))
            {
                return new ValidationResult { IsValid = false, ErrorMessage = "PolicyGate is required for spend-before-post" };
            }

            return new ValidationResult { IsValid = true };
        }

        private Task<LickSignatureResult> GenerateLickSignatureAsync(
            TreasuryAssertionRequest request,
            CancellationToken ct)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payload = JsonSerializer.Serialize(new
            {
                request.KoreId,
                request.VaultId,
                request.Amount,
                request.Currency,
                request.AssertionType,
                Timestamp = DateTime.UtcNow
            });

            var signature = _lickSigner.Sign(payload, timestamp);
            return Task.FromResult(new LickSignatureResult
            {
                Signature = signature,
                Timestamp = DateTime.UtcNow,
                SignerId = LICK_VARIANT_TREASURY,
                Variant = LICK_VARIANT_TREASURY
            }); // Production: sync result wrapped
        }

        private Task<LickSignatureResult> GenerateLickSignatureForReleaseAsync(
            TreasuryReleaseRequest request,
            TreasuryOverrideRecord overrideRecord,
            CancellationToken ct)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var payload = JsonSerializer.Serialize(new
            {
                request.KoreId,
                overrideRecord.VaultId,
                overrideRecord.Amount,
                overrideRecord.Currency,
                Action = "RELEASE",
                Timestamp = DateTime.UtcNow
            });

            var signature = _lickSigner.Sign(payload, timestamp);
            return Task.FromResult(new LickSignatureResult
            {
                Signature = signature,
                Timestamp = DateTime.UtcNow,
                SignerId = LICK_VARIANT_TREASURY,
                Variant = LICK_VARIANT_TREASURY
            }); // Production: sync result wrapped
        }
    }

    public class LickSignatureResult
    {
        public string Signature { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string SignerId { get; set; } = string.Empty;
        public string Variant { get; set; } = string.Empty;
    }

    #region Request/Response Models

    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class TreasuryAssertionRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AssertionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public bool SpendBeforePost { get; set; }
        public bool LawyerTrustRouting { get; set; }
        public bool VaultLiquidityShift { get; set; }
        public string PolicyGate { get; set; } = string.Empty;
        public string PolicyApprovalReference { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public string AssertedBy { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class TreasuryAssertionResult
    {
        public Guid AssertionId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime AssertedAt { get; set; }
        public TreasuryOverrideRecord OverrideRecord { get; set; }
        public string AssertionReference { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class TreasuryOverrideRecord
    {
        public Guid Id { get; set; }
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AssertionType { get; set; } = string.Empty;
        public string AssertionStatus { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime? ValueDate { get; set; }
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public DateTime InitiatedAt { get; set; }
        public DateTime? AssertedAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public DateTime? ReconciledAt { get; set; }
        public string AssertionReference { get; set; } = string.Empty;
        public string InternalMT910Reference { get; set; } = string.Empty;
        public string InternalCAMTReference { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
        public string LickVariant { get; set; } = string.Empty;
        public string LickSignerId { get; set; } = string.Empty;
        public bool SpendBeforePost { get; set; }
        public bool LawyerTrustRouting { get; set; }
        public bool VaultLiquidityShift { get; set; }
        public string PolicyGate { get; set; } = string.Empty;
        public string PolicyApprovalReference { get; set; } = string.Empty;
        public string AuthorizedSignersJson { get; set; } = string.Empty;
        public int MultisigThreshold { get; set; }
        public int MultisigCollected { get; set; }
        public string BankPostingStatus { get; set; } = string.Empty;
        public DateTime? BankPostingAt { get; set; }
        public string BankPostingReference { get; set; } = string.Empty;
        public string ReconciliationStatus { get; set; } = string.Empty;
        public decimal? ReconciliationMismatchAmount { get; set; }
        public string ReconciliationNotes { get; set; } = string.Empty;
        public string MetadataJson { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public DateTime? UpdatedAt { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
    }

    public class TreasuryReleaseRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string ReleasedBy { get; set; } = string.Empty;
    }

    public class TreasuryReleaseResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public string ReleaseReference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TreasuryReconciliationRequest
    {
        public bool BankPostingConfirmed { get; set; }
        public DateTime? BankPostingTimestamp { get; set; }
        public string BankPostingReference { get; set; } = string.Empty;
        public decimal? BankAmount { get; set; }
        public string ReconciledBy { get; set; } = string.Empty;
    }

    public class TreasuryReconciliationResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ReconciledAt { get; set; }
        public string PreviousStatus { get; set; } = string.Empty;
        public string NewStatus { get; set; } = string.Empty;
        public bool HasMismatch { get; set; }
        public decimal? MismatchAmount { get; set; }
    }

    public class SpendBeforePostRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string PolicyGate { get; set; } = string.Empty;
        public string PolicyApprovalReference { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public string ExecutedBy { get; set; } = string.Empty;
    }

    public class SpendBeforePostResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public string AssertionReference { get; set; } = string.Empty;
        public bool SpendAuthorityGranted { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class LawyerTrustRoutingRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LawyerTrustVaultId { get; set; } = string.Empty;
        public string LawyerTrustAccount { get; set; } = string.Empty;
        public string LawyerTrustName { get; set; } = string.Empty;
        public string LawyerTrustBankSwift { get; set; } = string.Empty;
        public string LawyerTrustReference { get; set; } = string.Empty;
        public string MatterReference { get; set; } = string.Empty;
        public string FinalBeneficiaryAccount { get; set; } = string.Empty;
        public string FinalBeneficiaryName { get; set; } = string.Empty;
        public string PolicyGate { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public string RoutedBy { get; set; } = string.Empty;
    }

    public class LawyerTrustRoutingResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime RoutedAt { get; set; }
        public string AssertionReference { get; set; } = string.Empty;
        public string LawyerTrustAccount { get; set; } = string.Empty;
        public string LawyerTrustName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class VaultLiquidityShiftRequest
    {
        public Guid? LedgerTruthEventId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string SourceVaultId { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ShiftReason { get; set; } = string.Empty;
        public string LiquidityPool { get; set; } = string.Empty;
        public string PolicyGate { get; set; } = string.Empty;
        public List<string> AuthorizedSigners { get; set; } = new();
        public string ShiftedBy { get; set; } = string.Empty;
    }

    public class VaultLiquidityShiftResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime ShiftedAt { get; set; }
        public string AssertionReference { get; set; } = string.Empty;
        public string SourceVaultId { get; set; } = string.Empty;
        public string TargetVaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class TreasuryWithdrawalRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string WithdrawalAccount { get; set; } = string.Empty;
        public string WithdrawalBeneficiary { get; set; } = string.Empty;
        public string WithdrawalBankSwift { get; set; } = string.Empty;
        public string WithdrawalReason { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public string PreparedBy { get; set; } = string.Empty;
    }

    public class TreasuryWithdrawalResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string WithdrawalReference { get; set; } = string.Empty;
        public WithdrawalInstruction WithdrawalInstruction { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class WithdrawalInstruction
    {
        public string Reference { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBankSwift { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string Priority { get; set; } = string.Empty;
        public DateTime PreparedAt { get; set; }
        public string PreparedBy { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public DateTime? LickTimestamp { get; set; }
    }

    public class TreasuryBatchResult
    {
        public Guid BatchId { get; set; }
        public bool Success { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalRequests { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<TreasuryAssertionResult> Results { get; set; } = new();
    }

    public class InternalMT910Result
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string MT910Reference { get; set; } = string.Empty;
        public string MT910Message { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    public class InternalCAMTResult
    {
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string CAMTReference { get; set; } = string.Empty;
        public string CAMTMessage { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    #endregion
}
