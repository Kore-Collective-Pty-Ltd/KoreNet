using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using KoreNet.Posting.Models;
using KoreNet.Posting.Events;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Common.Fabric.Genesis.Activation;

using LocalPostingType = KoreNet.Posting.Models.PostingType;
using LocalPostingAdmissibility = KoreNet.Posting.Models.PostingAdmissibility;
using LocalReconciliationRequest = KoreNet.Posting.Models.ReconciliationRequest;
using LocalReconciliationStatus = KoreNet.Posting.Models.ReconciliationStatus;
using FabricPostingType = Common.Fabric.Genesis.Activation.PostingType;
using FabricPostingAdmissibility = Common.Fabric.Genesis.Activation.PostingAdmissibility;
using FabricActivationState = Common.Fabric.Genesis.Activation.ActivationState;
using VaultPostingEntry = Common.Fabric.Genesis.Activation.VaultPostingEntry;

namespace KoreNet.Posting.Services;

/// <summary>
/// Posting engine implementation for Phase 2 ledger posting operations
/// Version: 7.7.7 - Bank-Grade Ledger Posting Logic
///
/// Posting only allowed in ACTIVE state
/// All postings auditable with hash chaining
/// Supports currencies: EUR, USD, ZAR, USDT, USDC, BTC, ETH, BNB, SOL
/// </summary>
public class PostingEngine : IPostingEngine
{
    private readonly ILogger<PostingEngine> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ILickSigner _lickSigner;
    private readonly IUniversalLickService _universalLickService;
    private readonly IPostingEventPublisher _eventPublisher;
    private readonly IVaultPostingRepository _repository;
    private readonly IActivationService _activationService;
    private readonly IKoreIdService _koreIdService;

    public PostingEngine(
        ILogger<PostingEngine> logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        IUniversalLickService universalLickService,
        IPostingEventPublisher eventPublisher,
        IVaultPostingRepository repository,
        IActivationService activationService,
        IKoreIdService koreIdService)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _universalLickService = universalLickService;
        _eventPublisher = eventPublisher;
        _repository = repository;
        _activationService = activationService;
        _koreIdService = koreIdService;
    }

    public async Task<PostingResponse> ApplyPostingAsync(PostingApplyRequest request, CancellationToken ct = default)
    {
        var response = new PostingResponse
        {
            VaultId = request.VaultId,
            EpochId = request.EpochId,
            TransactionId = request.TransactionId,
            Type = request.Type,
            Amount = request.Amount,
            Currency = request.Currency,
            PostedAtUtc = DateTime.UtcNow
        };

        try
        {
            _logger.LogInformation(
                "POSTING: Applying {Type} posting of {Amount} {Currency} to vault {VaultId}",
                request.Type, request.Amount, request.Currency, request.VaultId);

            var activationStatus = await _activationService.GetCurrentActivationAsync(request.EpochId, ct);
            if (activationStatus == null || activationStatus.CurrentState != FabricActivationState.ACTIVE)
            {
                response.Success = false;
                response.Admissibility = LocalPostingAdmissibility.ACTIVATION_REQUIRED;
                response.ErrorCode = "ACTIVATION_REQUIRED";
                response.ErrorMessage = $"Posting not allowed. Epoch {request.EpochId} is not in ACTIVE state. Current state: {activationStatus?.CurrentState ?? FabricActivationState.GENESIS_LOCKED}";

                await PublishRejectedEvent(request, LocalPostingAdmissibility.ACTIVATION_REQUIRED, response.ErrorMessage);
                return response;
            }

            if (!SupportedCurrencies.IsSupported(request.Currency))
            {
                response.Success = false;
                response.Admissibility = LocalPostingAdmissibility.CURRENCY_MISMATCH;
                response.ErrorCode = "UNSUPPORTED_CURRENCY";
                response.ErrorMessage = $"Currency {request.Currency} is not supported. Supported: {string.Join(", ", SupportedCurrencies.All)}";

                await PublishRejectedEvent(request, LocalPostingAdmissibility.CURRENCY_MISMATCH, response.ErrorMessage);
                return response;
            }

            // Duplicate-posting guard: an exact-key posting (same vault, epoch,
            // type, amount and external reference) must never land twice. Repair
            // loops and evidence replays have repeatedly re-credited beneficiary
            // vaults by reposting the same reference — inflating client balances
            // with phantom money. Reversals are unaffected (they carry distinct
            // REV- references). References that are empty cannot be deduped and
            // skip the guard.
            if (!string.IsNullOrWhiteSpace(request.ExternalReference))
            {
                var duplicate = await _repository.FindPostingByExternalReferenceAsync(
                    request.VaultId, request.EpochId, request.ExternalReference, ct);
                if (duplicate != null
                    && duplicate.Type == (request.Type == LocalPostingType.CREDIT ? FabricPostingType.CREDIT : FabricPostingType.DEBIT)
                    && duplicate.Amount == request.Amount)
                {
                    response.Success = false;
                    response.Admissibility = LocalPostingAdmissibility.DUPLICATE_REFERENCE;
                    response.ErrorCode = "DUPLICATE_EXTERNAL_REFERENCE";
                    response.ErrorMessage =
                        $"Posting refused: reference '{request.ExternalReference}' already posted to vault {request.VaultId} " +
                        $"as {duplicate.PostingId} ({duplicate.Type} {duplicate.Amount} {duplicate.Currency} at {duplicate.PostedAtUtc:O}). " +
                        "Exact-duplicate reposts are never legitimate; use a distinct reference or a reversal.";

                    _logger.LogWarning(
                        "POSTING: duplicate reference {ExternalReference} refused on vault {VaultId} (original {OriginalPostingId})",
                        request.ExternalReference, request.VaultId, duplicate.PostingId);

                    await PublishRejectedEvent(request, LocalPostingAdmissibility.DUPLICATE_REFERENCE, response.ErrorMessage);
                    return response;
                }
            }

            var admissibilityCheck = await CheckAdmissibilityAsync(new AdmissibilityCheckRequest
            {
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                Type = request.Type,
                Amount = request.Amount,
                Currency = request.Currency
            }, ct);

            if (!admissibilityCheck.IsAdmissible)
            {
                response.Success = false;
                response.Admissibility = admissibilityCheck.Admissibility;
                response.ErrorCode = admissibilityCheck.Admissibility.ToString();
                response.ErrorMessage = admissibilityCheck.RejectionReason ?? "Posting not admissible";
                response.BalanceBefore = admissibilityCheck.AvailableBalance;
                response.BalanceAfter = admissibilityCheck.AvailableBalance;

                await PublishRejectedEvent(request, admissibilityCheck.Admissibility, response.ErrorMessage);
                return response;
            }

            // Get current balance from snapshot or calculate from last posting
            var snapshot = await _repository.GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);
            var currentBalance = snapshot?.AvailableBalance ?? 0m;
            var lastPosting = await _repository.GetLastPostingAsync(request.VaultId, request.EpochId, ct);

            decimal newBalance;
            if (request.Type == LocalPostingType.CREDIT)
            {
                newBalance = currentBalance + request.Amount;
            }
            else
            {
                newBalance = currentBalance - request.Amount;
            }

            var postingId = GeneratePostingId();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var postingData = $"{postingId}:{request.VaultId}:{request.EpochId}:{request.TransactionId}:{request.Type}:{request.Amount}:{request.Currency}:{currentBalance}:{newBalance}:{timestamp}";
            var postingHash = ComputeHash(postingData);
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(postingData, "posting", ct);

            var postingEntry = new VaultPostingEntry
            {
                PostingId = postingId,
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                TransactionId = request.TransactionId,
                Type = MapToFabricPostingType(request.Type),
                Amount = request.Amount,
                Currency = request.Currency,
                BalanceBefore = currentBalance,
                BalanceAfter = newBalance,
                Admissibility = FabricPostingAdmissibility.ADMISSIBLE,
                PostedAtUtc = DateTime.UtcNow,
                PostedBy = request.PostedBy,
                Narrative = request.Narrative,
                CounterpartyVaultId = request.CounterpartyVaultId,
                ExternalReference = request.ExternalReference,
                Hash = postingHash,
                PreviousPostingHash = lastPosting?.Hash
            };

            await _repository.InsertPostingAsync(postingEntry, ct);

            await _repository.UpdateBalanceSnapshotAsync(
                request.VaultId, request.EpochId, newBalance, postingId, request.Currency, postingHash, ct);

            await _auditTrail.LogAsync("Posting.Applied", new
            {
                postingId,
                request.VaultId,
                request.EpochId,
                request.TransactionId,
                type = request.Type.ToString(),
                request.Amount,
                request.Currency,
                balanceBefore = currentBalance,
                balanceAfter = newBalance,
                postedBy = request.PostedBy,
                narrative = request.Narrative,
                hash = postingHash,
                previousHash = lastPosting?.Hash,
                timestamp
            });

            var appliedEvent = new PostingAppliedEvent
            {
                PostingId = postingId,
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                TransactionId = request.TransactionId,
                Type = request.Type,
                Amount = request.Amount,
                Currency = request.Currency,
                BalanceBefore = currentBalance,
                BalanceAfter = newBalance,
                PostedBy = request.PostedBy,
                Narrative = request.Narrative,
                CounterpartyVaultId = request.CounterpartyVaultId,
                ExternalReference = request.ExternalReference,
                Hash = postingHash,
                PreviousPostingHash = lastPosting?.Hash,
                CorrelationId = request.CorrelationId,
                AuditHash = postingHash,
                Metadata = request.Metadata
            };

            await _eventPublisher.PublishPostingAppliedAsync(appliedEvent, ct);

            response.Success = true;
            response.PostingId = postingId;
            response.Admissibility = LocalPostingAdmissibility.ADMISSIBLE;
            response.BalanceBefore = currentBalance;
            response.BalanceAfter = newBalance;
            response.LickSignature = lickResult.Signature;
            response.AuditHash = postingHash;
            response.PreviousPostingHash = lastPosting?.Hash;

            _logger.LogInformation(
                "POSTING: Successfully applied {Type} posting {PostingId}. Balance: {Before} -> {After} {Currency}",
                request.Type, postingId, currentBalance, newBalance, request.Currency);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to apply posting for vault {VaultId}", request.VaultId);
            throw;
        }
    }

    public async Task<AdmissibilityCheckResponse> CheckAdmissibilityAsync(AdmissibilityCheckRequest request, CancellationToken ct = default)
    {
        var response = new AdmissibilityCheckResponse
        {
            VaultId = request.VaultId,
            EpochId = request.EpochId,
            Type = request.Type,
            RequestedAmount = request.Amount,
            Currency = request.Currency,
            CheckedAtUtc = DateTime.UtcNow
        };

        try
        {
            var activationStatus = await _activationService.GetCurrentActivationAsync(request.EpochId, ct);
            if (activationStatus == null || activationStatus.CurrentState != FabricActivationState.ACTIVE)
            {
                response.IsAdmissible = false;
                response.Admissibility = LocalPostingAdmissibility.ACTIVATION_REQUIRED;
                response.RejectionReason = $"Epoch {request.EpochId} is not in ACTIVE state";
                return response;
            }

            if (!SupportedCurrencies.IsSupported(request.Currency))
            {
                response.IsAdmissible = false;
                response.Admissibility = LocalPostingAdmissibility.CURRENCY_MISMATCH;
                response.RejectionReason = $"Currency {request.Currency} is not supported";
                return response;
            }

            // Get current balance from snapshot
            var balanceSnapshot = await _repository.GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);
            var currentBalance = balanceSnapshot?.AvailableBalance ?? 0m;
            response.AvailableBalance = currentBalance;

            if (request.Type == LocalPostingType.DEBIT)
            {
                if (currentBalance < request.Amount)
                {
                    response.IsAdmissible = false;
                    response.Admissibility = LocalPostingAdmissibility.INSUFFICIENT_BALANCE;
                    response.RejectionReason = $"Insufficient balance. Available: {currentBalance} {request.Currency}, Requested: {request.Amount} {request.Currency}";
                    return response;
                }
            }

            if (request.Amount <= 0)
            {
                response.IsAdmissible = false;
                response.Admissibility = LocalPostingAdmissibility.REJECTED;
                response.RejectionReason = "Amount must be greater than zero";
                return response;
            }

            response.IsAdmissible = true;
            response.Admissibility = LocalPostingAdmissibility.ADMISSIBLE;

            var checkedEvent = new AdmissibilityCheckedEvent
            {
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                Type = request.Type,
                RequestedAmount = request.Amount,
                AvailableBalance = currentBalance,
                Currency = request.Currency,
                IsAdmissible = true,
                Admissibility = LocalPostingAdmissibility.ADMISSIBLE
            };

            await _eventPublisher.PublishAdmissibilityCheckedAsync(checkedEvent, ct);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to check admissibility for vault {VaultId}", request.VaultId);

            response.IsAdmissible = false;
            response.Admissibility = LocalPostingAdmissibility.REJECTED;
            response.RejectionReason = ex.Message;
            return response;
        }
    }

    public async Task<BalanceSnapshot> GetBalanceSnapshotAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        try
        {
            var snapshot = await _repository.GetBalanceSnapshotAsync(vaultId, epochId, ct);

            // Get posting history to calculate posting count
            var postingHistory = await _repository.GetPostingHistoryAsync(vaultId, epochId, 10000, ct);
            var postingCount = postingHistory?.Count ?? 0;

            // Map VaultBalanceSnapshot properties (LedgerBalance -> TotalBalance, BalanceHash -> LastPostingHash)
            var totalBalance = snapshot?.LedgerBalance ?? 0m;
            var availableBalance = snapshot?.AvailableBalance ?? 0m;
            var pendingDebits = snapshot?.PendingDebits ?? 0m;
            var pendingCredits = snapshot?.PendingCredits ?? 0m;
            var currency = snapshot?.Currency ?? "USD";
            var lastPostingId = snapshot?.LastPostingId ?? string.Empty;
            var lastPostingHash = snapshot?.BalanceHash ?? string.Empty;

            var snapshotEvent = new BalanceSnapshotEvent
            {
                VaultId = vaultId,
                EpochId = epochId,
                AvailableBalance = availableBalance,
                PendingDebits = pendingDebits,
                PendingCredits = pendingCredits,
                TotalBalance = totalBalance,
                Currency = currency,
                LastPostingId = lastPostingId,
                LastPostingHash = lastPostingHash,
                PostingCount = postingCount
            };

            await _eventPublisher.PublishBalanceSnapshotAsync(snapshotEvent, ct);

            return new BalanceSnapshot
            {
                VaultId = vaultId,
                EpochId = epochId,
                AvailableBalance = availableBalance,
                PendingDebits = pendingDebits,
                PendingCredits = pendingCredits,
                TotalBalance = totalBalance,
                Currency = currency,
                SnapshotAtUtc = DateTime.UtcNow,
                LastPostingId = lastPostingId,
                LastPostingHash = lastPostingHash,
                PostingCount = postingCount
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to get balance snapshot for vault {VaultId}", vaultId);
            throw;
        }
    }

    public async Task<ReconciliationResponse> ReconcileAsync(LocalReconciliationRequest request, CancellationToken ct = default)
    {
        var response = new ReconciliationResponse
        {
            VaultId = request.VaultId,
            EpochId = request.EpochId,
            ExpectedBalance = request.ExpectedBalance,
            Currency = request.Currency,
            ReconciledAtUtc = DateTime.UtcNow
        };

        try
        {
            _logger.LogInformation(
                "POSTING: Reconciling vault {VaultId} with expected balance {Expected} {Currency}",
                request.VaultId, request.ExpectedBalance, request.Currency);

            var snapshot = await _repository.GetBalanceSnapshotAsync(request.VaultId, request.EpochId, ct);

            // Calculate posting stats from posting history since GetPostingStatsAsync doesn't exist
            var postingHistory = await _repository.GetPostingHistoryAsync(request.VaultId, request.EpochId, 10000, ct);
            var totalDebits = postingHistory?.Count(p => p.Type == FabricPostingType.DEBIT) ?? 0;
            var totalCredits = postingHistory?.Count(p => p.Type == FabricPostingType.CREDIT) ?? 0;
            var totalDebitAmount = postingHistory?.Where(p => p.Type == FabricPostingType.DEBIT).Sum(p => p.Amount) ?? 0m;
            var totalCreditAmount = postingHistory?.Where(p => p.Type == FabricPostingType.CREDIT).Sum(p => p.Amount) ?? 0m;

            var actualBalance = snapshot?.AvailableBalance ?? 0m;
            response.ActualBalance = actualBalance;
            response.Variance = request.ExpectedBalance - actualBalance;
            response.TotalDebits = totalDebits;
            response.TotalCredits = totalCredits;
            response.TotalDebitAmount = totalDebitAmount;
            response.TotalCreditAmount = totalCreditAmount;

            var reconciliationId = GenerateReconciliationId();
            response.ReconciliationId = reconciliationId;

            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var reconciliationData = $"{reconciliationId}:{request.VaultId}:{request.EpochId}:{request.ExpectedBalance}:{actualBalance}:{response.Variance}:{timestamp}";
            var lickResult = await _universalLickService.GenerateLickSignatureAsync(reconciliationData, "reconciliation", ct);
            var auditHash = ComputeHash(reconciliationData);

            if (Math.Abs(response.Variance) < 0.0001m)
            {
                response.Success = true;
                response.Status = LocalReconciliationStatus.BALANCED;

                await _auditTrail.LogAsync("Posting.Reconciliation.Balanced", new
                {
                    reconciliationId,
                    request.VaultId,
                    request.EpochId,
                    expectedBalance = request.ExpectedBalance,
                    actualBalance,
                    variance = response.Variance,
                    reconciledBy = request.ReconciledBy,
                    timestamp
                });

                var completedEvent = new ReconciliationCompletedEvent
                {
                    ReconciliationId = reconciliationId,
                    VaultId = request.VaultId,
                    EpochId = request.EpochId,
                    Status = LocalReconciliationStatus.BALANCED,
                    ExpectedBalance = request.ExpectedBalance,
                    ActualBalance = actualBalance,
                    Variance = response.Variance,
                    Currency = request.Currency,
                    TotalDebits = totalDebits,
                    TotalCredits = totalCredits,
                    TotalDebitAmount = totalDebitAmount,
                    TotalCreditAmount = totalCreditAmount,
                    ReconciledBy = request.ReconciledBy,
                    CorrelationId = request.CorrelationId,
                    AuditHash = auditHash
                };

                await _eventPublisher.PublishReconciliationCompletedAsync(completedEvent, ct);
            }
            else
            {
                response.Success = false;
                response.Status = LocalReconciliationStatus.UNBALANCED;
                response.ErrorCode = "BALANCE_MISMATCH";
                response.ErrorMessage = $"Balance mismatch. Expected: {request.ExpectedBalance}, Actual: {actualBalance}, Variance: {response.Variance}";

                await _auditTrail.LogAsync("Posting.Reconciliation.Unbalanced", new
                {
                    reconciliationId,
                    request.VaultId,
                    request.EpochId,
                    expectedBalance = request.ExpectedBalance,
                    actualBalance,
                    variance = response.Variance,
                    reconciledBy = request.ReconciledBy,
                    timestamp
                });

                var failedEvent = new ReconciliationFailedEvent
                {
                    VaultId = request.VaultId,
                    EpochId = request.EpochId,
                    ErrorCode = "BALANCE_MISMATCH",
                    ErrorMessage = response.ErrorMessage,
                    ExpectedBalance = request.ExpectedBalance,
                    ActualBalance = actualBalance,
                    Variance = response.Variance,
                    Currency = request.Currency,
                    AttemptedBy = request.ReconciledBy,
                    CorrelationId = request.CorrelationId,
                    AuditHash = auditHash
                };

                await _eventPublisher.PublishReconciliationFailedAsync(failedEvent, ct);
            }

            response.LickSignature = lickResult.Signature;
            response.AuditHash = auditHash;

            _logger.LogInformation(
                "POSTING: Reconciliation {ReconciliationId} completed. Status: {Status}, Variance: {Variance}",
                reconciliationId, response.Status, response.Variance);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to reconcile vault {VaultId}", request.VaultId);
            throw;
        }
    }

    public async Task<PostingHistoryResponse> GetPostingHistoryAsync(PostingHistoryRequest request, CancellationToken ct = default)
    {
        try
        {
            // Get all posting history and filter in-memory since repository only supports (vaultId, epochId, limit)
            var allEntries = await _repository.GetPostingHistoryAsync(
                request.VaultId,
                request.EpochId,
                10000, // Get all entries for filtering
                ct);

            // Apply filters in-memory
            var filteredEntries = allEntries.AsEnumerable();

            if (request.FromDate.HasValue)
                filteredEntries = filteredEntries.Where(e => e.PostedAtUtc >= request.FromDate.Value);

            if (request.ToDate.HasValue)
                filteredEntries = filteredEntries.Where(e => e.PostedAtUtc <= request.ToDate.Value);

            if (request.Type.HasValue)
                filteredEntries = filteredEntries.Where(e => e.Type == MapToFabricPostingType(request.Type.Value));

            var totalCount = filteredEntries.Count();
            var pagedEntries = filteredEntries
                .Skip(request.Offset)
                .Take(request.Limit)
                .ToList();

            return new PostingHistoryResponse
            {
                VaultId = request.VaultId,
                Entries = pagedEntries.Select(MapToLocalPostingEntry).ToList(),
                TotalCount = totalCount,
                ReturnedCount = pagedEntries.Count,
                HasMore = request.Offset + pagedEntries.Count < totalCount
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to get posting history for vault {VaultId}", request.VaultId);
            throw;
        }
    }

    public async Task<PostingEntry?> GetPostingByIdAsync(string postingId, CancellationToken ct = default)
    {
        try
        {
            // GetPostingByIdAsync doesn't exist on IVaultPostingRepository
            // We need to search through posting history to find the entry by ID
            // This is inefficient but necessary given the interface constraints
            _logger.LogWarning("POSTING: GetPostingByIdAsync requires searching all vaults - consider caching or extending repository interface");

            // Since we don't have a direct lookup, return null
            // In production, this should be extended to search across known vaults or use a separate index
            return null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to get posting {PostingId}", postingId);
            throw;
        }
    }

    public async Task<bool> VerifyHashChainAsync(string vaultId, string epochId, CancellationToken ct = default)
    {
        try
        {
            _logger.LogInformation("POSTING: Verifying hash chain for vault {VaultId}", vaultId);

            // GetPostingHistoryAsync only takes (vaultId, epochId, limit, ct)
            var entries = await _repository.GetPostingHistoryAsync(vaultId, epochId, 10000, ct);

            if (entries == null || entries.Count == 0)
            {
                return true;
            }

            // GetPostingHistoryAsync returns newest-first (descending PostedAtUtc);
            // chain links must be walked oldest-first.
            var ordered = entries.OrderBy(e => e.PostedAtUtc).ToList();

            for (int i = 1; i < ordered.Count; i++)
            {
                var current = ordered[i];
                var previous = ordered[i - 1];

                if (current.PreviousPostingHash != previous.Hash)
                {
                    _logger.LogError(
                        "POSTING: Hash chain broken at posting {PostingId}. Expected previous hash: {Expected}, Actual: {Actual}",
                        current.PostingId, previous.Hash, current.PreviousPostingHash);

                    await _auditTrail.LogAsync("Posting.HashChain.Broken", new
                    {
                        vaultId,
                        epochId,
                        brokenAtPostingId = current.PostingId,
                        expectedPreviousHash = previous.Hash,
                        actualPreviousHash = current.PreviousPostingHash,
                        timestamp = DateTime.UtcNow
                    });

                    return false;
                }
            }

            _logger.LogInformation("POSTING: Hash chain verified successfully for vault {VaultId}", vaultId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "POSTING: Failed to verify hash chain for vault {VaultId}", vaultId);
            throw;
        }
    }

    private async Task PublishRejectedEvent(PostingApplyRequest request, LocalPostingAdmissibility admissibility, string reason)
    {
        var rejectedEvent = new PostingRejectedEvent
        {
            VaultId = request.VaultId,
            EpochId = request.EpochId,
            TransactionId = request.TransactionId,
            Type = request.Type,
            Amount = request.Amount,
            Currency = request.Currency,
            Admissibility = admissibility,
            RejectionReason = reason,
            AttemptedBy = request.PostedBy,
            CorrelationId = request.CorrelationId
        };

        await _eventPublisher.PublishPostingRejectedAsync(rejectedEvent);

        await _auditTrail.LogAsync("Posting.Rejected", new
        {
            request.VaultId,
            request.EpochId,
            request.TransactionId,
            type = request.Type.ToString(),
            request.Amount,
            request.Currency,
            admissibility = admissibility.ToString(),
            reason,
            attemptedBy = request.PostedBy,
            timestamp = DateTime.UtcNow
        });
    }

    private static PostingEntry MapToLocalPostingEntry(VaultPostingEntry entry)
    {
        return new PostingEntry
        {
            Id = entry.Id,
            PostingId = entry.PostingId,
            VaultId = entry.VaultId,
            EpochId = entry.EpochId,
            TransactionId = entry.TransactionId,
            Type = MapToLocalPostingType(entry.Type),
            Amount = entry.Amount,
            Currency = entry.Currency,
            BalanceBefore = entry.BalanceBefore,
            BalanceAfter = entry.BalanceAfter,
            Admissibility = MapToLocalAdmissibility(entry.Admissibility),
            PostedAtUtc = entry.PostedAtUtc,
            PostedBy = entry.PostedBy,
            Narrative = entry.Narrative,
            CounterpartyVaultId = entry.CounterpartyVaultId,
            ExternalReference = entry.ExternalReference,
            Hash = entry.Hash,
            PreviousPostingHash = entry.PreviousPostingHash
        };
    }

    private static LocalPostingType MapToLocalPostingType(FabricPostingType type)
    {
        return type switch
        {
            FabricPostingType.DEBIT => LocalPostingType.DEBIT,
            FabricPostingType.CREDIT => LocalPostingType.CREDIT,
            _ => LocalPostingType.CREDIT
        };
    }

    private static FabricPostingType MapToFabricPostingType(LocalPostingType type)
    {
        return type switch
        {
            LocalPostingType.DEBIT => FabricPostingType.DEBIT,
            LocalPostingType.CREDIT => FabricPostingType.CREDIT,
            _ => FabricPostingType.CREDIT
        };
    }

    private static LocalPostingAdmissibility MapToLocalAdmissibility(FabricPostingAdmissibility admissibility)
    {
        return admissibility switch
        {
            FabricPostingAdmissibility.ADMISSIBLE => LocalPostingAdmissibility.ADMISSIBLE,
            FabricPostingAdmissibility.INSUFFICIENT_BALANCE => LocalPostingAdmissibility.INSUFFICIENT_BALANCE,
            FabricPostingAdmissibility.LIMIT_EXCEEDED => LocalPostingAdmissibility.LIMIT_EXCEEDED,
            FabricPostingAdmissibility.VAULT_LOCKED => LocalPostingAdmissibility.VAULT_LOCKED,
            FabricPostingAdmissibility.COMPLIANCE_HOLD => LocalPostingAdmissibility.COMPLIANCE_HOLD,
            FabricPostingAdmissibility.EPOCH_MISMATCH => LocalPostingAdmissibility.EPOCH_MISMATCH,
            FabricPostingAdmissibility.SIGNATURE_REQUIRED => LocalPostingAdmissibility.SIGNATURE_REQUIRED,
            FabricPostingAdmissibility.REJECTED => LocalPostingAdmissibility.REJECTED,
            _ => LocalPostingAdmissibility.REJECTED
        };
    }

    private string GeneratePostingId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
        return $"POST-{timestamp}-{random}";
    }

    private string GenerateReconciliationId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = Guid.NewGuid().ToString("N")[..8].ToUpper();
        return $"RECON-{timestamp}-{random}";
    }

    private string ComputeHash(string data)
    {
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(data);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
