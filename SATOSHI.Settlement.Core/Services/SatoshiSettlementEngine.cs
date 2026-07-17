using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using SATOSHI.Settlement.Core.Domain;
using SATOSHI.Settlement.Core.Enums;

namespace SATOSHI.Settlement.Core.Services;

/// <summary>
/// Production implementation of <see cref="ISatoshiSettlementEngine"/>.
///
/// Architecture:
///   - Single-writer model via <see cref="ISatoshiSettlementLock"/> (Redis when configured).
///   - All state transitions validated by SatoshiSettlementStateMachine.
///   - FINAL transition requires KoreChain TxId — no exceptions.
///   - Amounts are NEVER auto-corrected.
///   - Persistence via <see cref="ISatoshiSettlementStore"/> (EF Core backed).
///
/// Idempotency model:
///   - Create: same IdempotencyKey returns same TransactionId, no side effects.
///   - State transitions: same IdempotencyKey returns cached result.
/// </summary>
public sealed class SatoshiSettlementEngine : ISatoshiSettlementEngine
{
    private readonly IKoreChainClient _koreChain;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly ILogger<SatoshiSettlementEngine> _logger;
    private readonly ISatoshiSettlementStore _store;
    private readonly ISatoshiSettlementLock _settlementLock;

    public SatoshiSettlementEngine(
        IKoreChainClient koreChain,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        ILogger<SatoshiSettlementEngine> logger,
        ISatoshiSettlementStore store,
        ISatoshiSettlementLock settlementLock)
    {
        _koreChain = koreChain ?? throw new ArgumentNullException(nameof(koreChain));
        _auditTrail = auditTrail ?? throw new ArgumentNullException(nameof(auditTrail));
        _structuredLogger = structuredLogger ?? throw new ArgumentNullException(nameof(structuredLogger));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
        _store = store ?? throw new ArgumentNullException(nameof(store));
        _settlementLock = settlementLock ?? throw new ArgumentNullException(nameof(settlementLock));
    }

    // ── Create ────────────────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> CreateAsync(CreateSettlementRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"create:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            if (request.Amount <= 0m)
                return Fail(request.CorrelationId, null, "AMOUNT_ERROR",
                    $"Amount must be positive. Got: {request.Amount}. Amount is NEVER auto-corrected.");

            var tx = new SatoshiSettlementTransaction(
                request.IdempotencyKey, request.CorrelationId, request.Amount,
                request.Currency, request.ValueDate, request.InstructingKoreId,
                request.DebtorKoreId, request.CreditorKoreId, request.TransactionType,
                request.IntermediaryKoreIds, request.LedgerEntryRef, request.SwiftMxRef);

            await _store.UpsertAsync(tx, ct);

            await _auditTrail.LogAsync("SATOSHI.TransactionCreated", new
            {
                tx.TransactionId, tx.Uetr, tx.CorrelationId,
                tx.Amount, tx.Currency, tx.ValueDate,
                tx.InstructingKoreId, tx.DebtorKoreId, tx.CreditorKoreId,
                tx.TransactionType
            });

            _logger.LogInformation(
                "SATOSHI transaction created. TxId={TxId} Amount={Amount} {Currency} CorrelationId={Corr}",
                tx.TransactionId, tx.Amount, tx.Currency, request.CorrelationId);

            var result = Ok(request.CorrelationId, tx.TransactionId, tx.CurrentState,
                new Dictionary<string, string>
                {
                    ["transactionId"] = tx.TransactionId,
                    ["uetr"] = tx.Uetr
                });

            await _store.SetCachedResultAsync($"create:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Authorize ─────────────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> AuthorizeAsync(AuthorizeSettlementRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND",
                    $"Transaction {request.TransactionId} not found.");

            if (string.IsNullOrWhiteSpace(request.LickSignature))
                return Fail(request.CorrelationId, request.TransactionId, "AUTH_ERROR",
                    "LICK signature is required for authorization.");

            tx.ApplyTransition(
                SatoshiTransactionState.AUTHORIZED,
                SatoshiTransitionReason.PRINCIPAL_AUTHORIZED,
                request.AuthorizingKoreId,
                request.CorrelationId,
                "Transaction authorized by principal.",
                metadata: new Dictionary<string, string>
                {
                    ["lickSigHash"] = ComputeShortHash(request.LickSignature)
                });

            await _store.UpsertAsync(tx, ct);
            await _auditTrail.LogAsync("SATOSHI.Authorized", new { tx.TransactionId, request.CorrelationId, request.AuthorizingKoreId });

            var result = Ok(request.CorrelationId, tx.TransactionId, tx.CurrentState);
            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Submit Clearing ───────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> SubmitClearingAsync(SubmitClearingRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND", $"Transaction {request.TransactionId} not found.");

            tx.ApplyTransition(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransitionReason.CLEARING_SUBMITTED,
                request.SubmittingKoreId, request.CorrelationId,
                $"Submitted to clearing. ClearingRef={request.ClearingNetworkRef}.",
                metadata: new Dictionary<string, string> { ["clearingRef"] = request.ClearingNetworkRef });

            tx.ApplyTransition(SatoshiTransactionState.CLEARING, SatoshiTransitionReason.CLEARING_CONFIRMED,
                request.SubmittingKoreId, request.CorrelationId,
                "Clearing network acknowledged. Clearing in progress.",
                metadata: new Dictionary<string, string> { ["clearingRef"] = request.ClearingNetworkRef });

            await _store.UpsertAsync(tx, ct);
            await _auditTrail.LogAsync("SATOSHI.ClearingSubmitted", new { tx.TransactionId, request.CorrelationId, request.ClearingNetworkRef });

            var result = Ok(request.CorrelationId, tx.TransactionId, tx.CurrentState,
                new Dictionary<string, string> { ["clearingRef"] = request.ClearingNetworkRef });
            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Confirm Clearing ──────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> ConfirmClearingAsync(ConfirmClearingRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND", $"Transaction {request.TransactionId} not found.");

            tx.ApplyTransition(SatoshiTransactionState.CLEARED, SatoshiTransitionReason.CLEARING_ACKNOWLEDGED,
                request.ConfirmingKoreId, request.CorrelationId,
                $"Clearing confirmed. ConfirmationRef={request.ClearingConfirmationRef}.",
                metadata: new Dictionary<string, string> { ["confirmationRef"] = request.ClearingConfirmationRef });

            await _store.UpsertAsync(tx, ct);
            await _auditTrail.LogAsync("SATOSHI.Cleared", new { tx.TransactionId, request.CorrelationId, request.ClearingConfirmationRef });

            var result = Ok(request.CorrelationId, tx.TransactionId, tx.CurrentState,
                new Dictionary<string, string> { ["confirmationRef"] = request.ClearingConfirmationRef });
            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Initiate Settlement ───────────────────────────────────────────────────

    public async Task<SettlementOperationResult> InitiateSettlementAsync(InitiateSettlementRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND", $"Transaction {request.TransactionId} not found.");

            tx.ApplyTransition(SatoshiTransactionState.PENDING_SETTLEMENT, SatoshiTransitionReason.SETTLEMENT_SUBMITTED,
                request.SettlementKoreId, request.CorrelationId,
                $"Settlement initiated. NetworkRef={request.SettlementNetworkRef}.",
                metadata: new Dictionary<string, string> { ["settlementRef"] = request.SettlementNetworkRef });

            tx.ApplyTransition(SatoshiTransactionState.SETTLING, SatoshiTransitionReason.SETTLEMENT_ACKNOWLEDGED,
                request.SettlementKoreId, request.CorrelationId,
                "Settlement network acknowledged. Books update in progress.");

            tx.ApplyTransition(SatoshiTransactionState.SETTLED, SatoshiTransitionReason.BOOKS_UPDATED,
                request.SettlementKoreId, request.CorrelationId,
                "Books updated. Awaiting KoreChain seal for FINAL.",
                metadata: new Dictionary<string, string>
                {
                    ["debitKoreId"] = tx.DebtorKoreId,
                    ["creditKoreId"] = tx.CreditorKoreId,
                    ["amount"] = tx.Amount.ToString("F18"),
                    ["currency"] = tx.Currency
                });

            await _store.UpsertAsync(tx, ct);
            await _auditTrail.LogAsync("SATOSHI.Settled", new { tx.TransactionId, request.CorrelationId, tx.Amount, tx.Currency });

            var result = Ok(request.CorrelationId, tx.TransactionId, tx.CurrentState);
            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Seal Final ────────────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> SealFinalAsync(SealFinalRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND", $"Transaction {request.TransactionId} not found.");

            if (string.IsNullOrWhiteSpace(request.KoreChainTxId))
                return Fail(request.CorrelationId, request.TransactionId, "ANCHOR_REQUIRED",
                    "KoreChain TxId is required to seal FINAL. Anchor the transaction before calling SealFinal.");

            await _koreChain.BroadcastAsync(
                $"SATOSHI-FINAL-{tx.TransactionId}",
                tx.TransactionId, request.KoreChainTxId,
                request.KoreChainTxId, ct);

            tx.ApplyTransition(SatoshiTransactionState.FINAL, SatoshiTransitionReason.KORECHAIN_SEALED,
                request.SealingKoreId, request.CorrelationId,
                $"Transaction FINAL. KoreChain sealed. TxId={request.KoreChainTxId}.",
                koreChainTxId: request.KoreChainTxId);

            await _store.UpsertAsync(tx, ct);

            await _auditTrail.LogAsync("SATOSHI.Final", new
            {
                tx.TransactionId, tx.Uetr, request.CorrelationId,
                KoreChainTxId = request.KoreChainTxId,
                tx.Amount, tx.Currency, tx.FinalizedAtUtc
            });

            _logger.LogInformation(
                "SATOSHI transaction FINAL. TxId={TxId} KoreChainTxId={KoreChainTxId} Amount={Amount} {Currency}",
                tx.TransactionId, request.KoreChainTxId, tx.Amount, tx.Currency);

            var result = Ok(request.CorrelationId, tx.TransactionId, SatoshiTransactionState.FINAL,
                new Dictionary<string, string>
                {
                    ["koreChainTxId"] = request.KoreChainTxId,
                    ["finalizedAtUtc"] = (tx.FinalizedAtUtc ?? DateTimeOffset.UtcNow).ToString("O")
                });

            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    // ── Void ──────────────────────────────────────────────────────────────────

    public async Task<SettlementOperationResult> VoidAsync(VoidTransactionRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        await using var _writerLock = await _settlementLock.AcquireAsync(ct);
        try
        {
            var cachedJson = await _store.GetCachedResultAsync($"op:{request.IdempotencyKey}", ct);
            if (cachedJson != null)
                return JsonSerializer.Deserialize<SettlementOperationResult>(cachedJson)!;

            var tx = await _store.GetByTransactionIdAsync(request.TransactionId, ct);
            if (tx == null)
                return Fail(request.CorrelationId, request.TransactionId, "NOT_FOUND", $"Transaction {request.TransactionId} not found.");

            if (!tx.IsVoidable)
                return Fail(request.CorrelationId, request.TransactionId, "VOID_NOT_PERMITTED",
                    $"Transaction in state {tx.CurrentState} cannot be voided. Void is only permitted from CREATED or AUTHORIZED.");

            tx.ApplyTransition(SatoshiTransactionState.VOIDED, SatoshiTransitionReason.MANUAL_VOID,
                request.RequestingKoreId, request.CorrelationId,
                $"Transaction voided. Reason: {request.VoidReason}.",
                metadata: new Dictionary<string, string> { ["voidReason"] = request.VoidReason });

            await _store.UpsertAsync(tx, ct);
            await _auditTrail.LogAsync("SATOSHI.Voided", new { tx.TransactionId, request.CorrelationId, request.RequestingKoreId, request.VoidReason });

            var result = Ok(request.CorrelationId, tx.TransactionId, SatoshiTransactionState.VOIDED);
            await _store.SetCachedResultAsync($"op:{request.IdempotencyKey}", JsonSerializer.Serialize(result), ct);
            return result;
        }
        catch
        {
            throw;
        }
    }

    public async Task<SatoshiSettlementTransaction?> GetTransactionAsync(string transactionId, CancellationToken ct = default)
    {
        return await _store.GetByTransactionIdAsync(transactionId, ct);
    }

    public async Task<IReadOnlyList<SatoshiSettlementEvent>> GetHistoryAsync(string transactionId, CancellationToken ct = default)
    {
        var tx = await _store.GetByTransactionIdAsync(transactionId, ct);
        if (tx == null) return Array.Empty<SatoshiSettlementEvent>();
        return tx.History;
    }

    public Task<IReadOnlyList<SatoshiSettlementTransaction>> ListByKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        return _store.ListByKoreIdAsync(koreId, ct);
    }

    // ── Private helpers ───────────────────────────────────────────────────────

    private static SettlementOperationResult Ok(
        string correlationId,
        string? transactionId,
        SatoshiTransactionState? state,
        IReadOnlyDictionary<string, string>? details = null) =>
        new(true, correlationId, transactionId, state, null, null, details);

    private static SettlementOperationResult Fail(
        string correlationId,
        string? transactionId,
        string errorCode,
        string errorMessage) =>
        new(false, correlationId, transactionId, null, errorCode, errorMessage);

    private static string ComputeShortHash(string input)
    {
        var bytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes)[..16].ToLowerInvariant();
    }
}
