using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.SettlementTruth;
using CoreBanking.Connectors.Module.Services;
using Microsoft.Extensions.Logging;

namespace CoreBanking.Connectors.Module.Abstractions;

/// <summary>
/// Base class for all core banking connectors.
/// Provides LICK signing, audit trail, and common validation.
/// Concrete connectors implement the system-specific communication.
/// </summary>
public abstract class CoreBankingConnectorBase : ICoreBankingConnector
{
    protected readonly ILogger _logger;
    protected readonly IAuditTrail _auditTrail;
    protected readonly ILickSigner _lickSigner;
    protected readonly HttpClient _httpClient;

    public abstract string ConnectorId { get; }
    public abstract string SystemName { get; }
    public virtual string Version => "7.7.7";

    protected CoreBankingConnectorBase(
        ILogger logger,
        IAuditTrail auditTrail,
        ILickSigner lickSigner,
        HttpClient httpClient)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _lickSigner = lickSigner;
        _httpClient = httpClient;
    }

    public async Task<ConnectorHealthResult> CheckHealthAsync(CancellationToken ct = default)
    {
        ct.ThrowIfCancellationRequested();
        try
        {
            _logger.LogInformation("[{Connector}] Checking health", ConnectorId);
            var result = await CheckHealthCoreAsync(ct);
            ct.ThrowIfCancellationRequested();
            await _auditTrail.LogAsync("ConnectorHealthCheck", new
            {
                ConnectorId,
                SystemName,
                result.IsHealthy,
                Timestamp = DateTime.UtcNow
            });
            ct.ThrowIfCancellationRequested();
            return result;
        }
        catch (Exception) when (ct.IsCancellationRequested)
        {
            throw new OperationCanceledException("Health check canceled by caller.", ct);
        }
        catch (Exception)
        {
            _logger.LogError("[{Connector}] Health check failed", ConnectorId);
            return new ConnectorHealthResult(false, ConnectorId, SystemName, Version, DateTime.UtcNow,
                "Health check failed.");
        }
    }

    public async Task<AccountDiscoveryResult> DiscoverAccountsAsync(
        AccountDiscoveryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Discovering accounts for institution {InstitutionId}",
            ConnectorId, request.InstitutionId);
        await _auditTrail.LogAsync("ConnectorAccountDiscovery", new
        {
            ConnectorId,
            request.InstitutionId,
            request.AccountType,
            request.Currency
        });
        return await DiscoverAccountsCoreAsync(request, ct);
    }

    public async Task<LedgerStateResult> QueryLedgerStateAsync(
        LedgerStateRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Querying ledger state for account {AccountId}",
            ConnectorId, request.AccountId);
        await _auditTrail.LogAsync("ConnectorLedgerStateQuery", new
        {
            ConnectorId,
            request.AccountId,
            request.Currency
        });
        return await QueryLedgerStateCoreAsync(request, ct);
    }

    public async Task<TransactionRetrievalResult> RetrieveTransactionsAsync(
        TransactionRetrievalRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Retrieving transactions for account {AccountId} from {From} to {To}",
            ConnectorId, request.AccountId, request.FromDate, request.ToDate);
        await _auditTrail.LogAsync("ConnectorTransactionRetrieval", new
        {
            ConnectorId,
            request.AccountId,
            request.FromDate,
            request.ToDate
        });
        return await RetrieveTransactionsCoreAsync(request, ct);
    }

    public async Task<PostingStatusResult> QueryPostingStatusAsync(
        PostingStatusRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Querying posting status for transaction {TransactionId}",
            ConnectorId, request.TransactionId);
        await _auditTrail.LogAsync("ConnectorPostingStatusQuery", new
        {
            ConnectorId,
            request.TransactionId,
            request.Uetr
        });
        return await QueryPostingStatusCoreAsync(request, ct);
    }

    public async Task<ArtifactRetrievalResult> RetrieveArtifactsAsync(
        ArtifactRetrievalRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Retrieving artifacts for transaction {TransactionId}",
            ConnectorId, request.TransactionId);
        await _auditTrail.LogAsync("ConnectorArtifactRetrieval", new
        {
            ConnectorId,
            request.TransactionId,
            request.ArtifactType
        });
        return await RetrieveArtifactsCoreAsync(request, ct);
    }

    public async Task<PostingExecutionResult> ExecutePostingAsync(
        PostingExecutionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Executing posting for account {AccountId}, amount {Amount} {Currency}",
            ConnectorId, request.AccountId, request.Amount, request.Currency);

        // Validate LICK signature before executing any posting
        if (string.IsNullOrEmpty(request.LickSignature))
        {
            _logger.LogError("[{Connector}] POSTING REJECTED: No LICK signature provided", ConnectorId);
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                "LICK signature required for posting execution", "MISSING_LICK_SIGNATURE");
        }

        if (!request.LickTimestamp.HasValue)
        {
            _logger.LogError("[{Connector}] POSTING REJECTED: No LICK timestamp provided", ConnectorId);
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                "LICK timestamp required for posting execution", "MISSING_LICK_TIMESTAMP");
        }

        // Cryptographically verify the LICK signature against the posting payload
        var sigPayload = FormattableString.Invariant($"{request.AccountId}|{request.Amount}|{request.Currency}|{request.PostingType}|{request.ValueDate:O}|{request.Reference}|{request.AuthorizedBy}|{request.CounterpartyAccount}|{request.CounterpartyName}|{request.RemittanceInfo}|{request.BookingInstructionId}|{request.Uetr}");
        if (!_lickSigner.Verify(sigPayload, request.LickTimestamp.Value, request.LickSignature))
        {
            _logger.LogError("[{Connector}] POSTING REJECTED: LICK signature verification failed for account {AccountId}",
                ConnectorId, request.AccountId);
            await _auditTrail.LogSecurityEventAsync("PostingLickVerificationFailed", request.AuthorizedBy, new
            {
                ConnectorId,
                request.AccountId,
                request.Amount,
                request.Currency,
                request.Reference
            });
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                "LICK signature verification failed", "INVALID_LICK_SIGNATURE");
        }

        // ── Payment-identity binding + duplicate-execution guard (W6) ──
        // Every posting must be bound to (paymentId, instructionHash) so it can
        // be correlated back to the payment instruction, and the same identity +
        // instruction must never post twice. Identity is resolved AFTER the LICK
        // check; a payment id reused with a different instruction fails closed.
        var identity = CoreBankingTruthGuards.ResolvePostingIdentity(request);
        if (!CoreBankingTruthGuards.TryBindPaymentIdentity(identity, out var identityConflict))
        {
            _logger.LogError("[{Connector}] POSTING REJECTED: {Conflict}", ConnectorId, identityConflict);
            await _auditTrail.LogSecurityEventAsync("PostingPaymentIdentityConflict", request.AuthorizedBy, new
            {
                ConnectorId,
                identity.PaymentId,
                identity.InstructionHash,
                request.AccountId,
                request.Amount,
                request.Currency
            });
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                identityConflict, "PAYMENT_IDENTITY_CONFLICT");
        }

        var executionId = !string.IsNullOrWhiteSpace(identity.ExecutionId)
            ? identity.ExecutionId.Trim()
            : $"CBEXEC-{Guid.NewGuid():N}";

        var execGate = await CoreBankingTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(identity.PaymentId, identity.InstructionHash),
            executionId, $"connector:{ConnectorId}", ct);
        if (!execGate.Granted)
        {
            _logger.LogWarning("[{Connector}] POSTING BLOCKED by duplicate-execution guard: {Code} — {Detail}",
                ConnectorId, execGate.Code, execGate.Detail);
            await _auditTrail.LogAsync("ConnectorPostingBlockedDuplicate", new
            {
                ConnectorId,
                identity.PaymentId,
                identity.InstructionHash,
                executionId,
                guardCode = execGate.Code,
                guardDetail = execGate.Detail
            });
            return new PostingExecutionResult(false, null, PostingStates.REJECTED, null,
                $"Posting blocked by duplicate-execution guard: {execGate.Code} — {execGate.Detail}",
                execGate.Code);
        }

        // Normalise the request so concrete connectors forward the resolved
        // payment identity (paymentId/instructionHash/executionId) upstream.
        request = request with
        {
            PaymentId = identity.PaymentId,
            InstructionHash = identity.InstructionHash,
            ExecutionId = executionId
        };

        await _auditTrail.LogAsync("ConnectorPostingExecution", new
        {
            ConnectorId,
            request.AccountId,
            request.Amount,
            request.Currency,
            request.Reference,
            request.AuthorizedBy,
            request.PaymentId,
            request.InstructionHash,
            executionId
        });

        PostingExecutionResult result;
        try
        {
            result = await ExecutePostingCoreAsync(request, ct);
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested)
        {
            // Cancellation mid-post is ambiguous — the instruction may have
            // reached the core banking system. Mark indeterminate (blocks
            // resubmission until resolved with evidence) and propagate.
            await MarkPostingIndeterminateAsync(executionId);
            throw;
        }
        catch (Exception)
        {
            // Unexpected failure around the posting call is ambiguous for the
            // same reason; fail closed as indeterminate rather than risk a
            // double submit on retry.
            await MarkPostingIndeterminateAsync(executionId);
            throw;
        }

        if (result.Success)
        {
            await CoreBankingTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                executionId, result.TransactionId ?? identity.PaymentId, CancellationToken.None);
        }
        else
        {
            await CoreBankingTruthGuards.DuplicateExecutions.MarkFailedAsync(executionId, CancellationToken.None);
        }

        return result;
    }

    private static async Task MarkPostingIndeterminateAsync(string executionId)
    {
        try
        {
            await CoreBankingTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(executionId, CancellationToken.None);
        }
        catch
        {
            // Guard bookkeeping must never mask the original posting failure.
        }
    }

    public async Task<NostroQueryResult> QueryNostroAsync(
        NostroQueryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("[{Connector}] Querying nostro account {NostroAccountId}",
            ConnectorId, request.NostroAccountId);
        await _auditTrail.LogAsync("ConnectorNostroQuery", new
        {
            ConnectorId,
            request.NostroAccountId,
            request.Currency
        });
        return await QueryNostroCoreAsync(request, ct);
    }

    // ── Abstract methods for concrete implementations ──
    protected abstract Task<ConnectorHealthResult> CheckHealthCoreAsync(CancellationToken ct);
    protected abstract Task<AccountDiscoveryResult> DiscoverAccountsCoreAsync(AccountDiscoveryRequest request, CancellationToken ct);
    protected abstract Task<LedgerStateResult> QueryLedgerStateCoreAsync(LedgerStateRequest request, CancellationToken ct);
    protected abstract Task<TransactionRetrievalResult> RetrieveTransactionsCoreAsync(TransactionRetrievalRequest request, CancellationToken ct);
    protected abstract Task<PostingStatusResult> QueryPostingStatusCoreAsync(PostingStatusRequest request, CancellationToken ct);
    protected abstract Task<ArtifactRetrievalResult> RetrieveArtifactsCoreAsync(ArtifactRetrievalRequest request, CancellationToken ct);
    protected abstract Task<PostingExecutionResult> ExecutePostingCoreAsync(PostingExecutionRequest request, CancellationToken ct);
    protected abstract Task<NostroQueryResult> QueryNostroCoreAsync(NostroQueryRequest request, CancellationToken ct);
}
