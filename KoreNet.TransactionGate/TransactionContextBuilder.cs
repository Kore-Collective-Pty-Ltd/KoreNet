using KoreNet.Governance.Contracts;
using KoreNet.Governance.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.TransactionGate;

/// <summary>
/// Builds TransactionContext from various request types for governance evaluation.
/// Maps controller/handler/orchestrator request models into the canonical governance context.
/// </summary>
public sealed class TransactionContextBuilder : ITransactionContextBuilder
{
    private readonly ILogger<TransactionContextBuilder> _logger;

    public TransactionContextBuilder(ILogger<TransactionContextBuilder> logger)
    {
        _logger = logger;
    }

    public Task<TransactionContext> BuildAsync(object request, CancellationToken cancellationToken = default)
    {
        var context = request switch
        {
            TransactionContext tc => tc, // Already a context
            IDictionary<string, object?> dict => BuildFromDictionary(dict),
            _ => BuildFromObject(request)
        };

        // Ensure required fields
        if (string.IsNullOrEmpty(context.TransactionId))
            context.TransactionId = Guid.NewGuid().ToString("N");
        if (string.IsNullOrEmpty(context.CorrelationId))
            context.CorrelationId = Guid.NewGuid().ToString("N");
        if (string.IsNullOrEmpty(context.IdempotencyKey))
            context.IdempotencyKey = context.TransactionId;
        if (context.InitiatedAtUtc == default)
            context.InitiatedAtUtc = DateTimeOffset.UtcNow;
        if (string.IsNullOrEmpty(context.Currency))
            context.Currency = "USD";
        if (string.IsNullOrEmpty(context.OperationType))
            context.OperationType = "Unknown";

        _logger.LogDebug("Built transaction context {TransactionId} for {OperationType} {Amount} {Currency}",
            context.TransactionId, context.OperationType, context.Amount, context.Currency);

        return Task.FromResult(context);
    }

    public Task<TransactionContext> BuildAsync(
        string operationType,
        string transactionId,
        string correlationId,
        string currency,
        decimal amount,
        string? sourceVaultId = null,
        string? destinationVaultId = null,
        string? sourceAccountId = null,
        string? destinationAccountId = null,
        string? corridorCode = null,
        string? paymentRail = null,
        string? counterpartyId = null,
        string? counterpartyBic = null,
        string? actorUserId = null,
        string? actorServiceId = null,
        string? channel = null,
        string? sourceSystem = null,
        Dictionary<string, string>? metadata = null,
        CancellationToken cancellationToken = default)
    {
        var context = new TransactionContext
        {
            TransactionId = transactionId,
            CorrelationId = correlationId,
            IdempotencyKey = transactionId,
            OperationType = operationType,
            Currency = currency,
            Amount = amount,
            SourceVaultId = sourceVaultId,
            DestinationVaultId = destinationVaultId,
            SourceAccountId = sourceAccountId,
            DestinationAccountId = destinationAccountId,
            CorridorCode = corridorCode,
            PaymentRail = paymentRail,
            CounterpartyId = counterpartyId,
            CounterpartyBic = counterpartyBic,
            ActorUserId = actorUserId,
            ActorServiceId = actorServiceId,
            Channel = channel ?? string.Empty,
            SourceSystem = sourceSystem ?? string.Empty,
            InitiatedAtUtc = DateTimeOffset.UtcNow,
            ContextBuiltAtUtc = DateTimeOffset.UtcNow
        };

        if (metadata != null)
        {
            foreach (var kvp in metadata)
                context.Metadata[kvp.Key] = kvp.Value;
        }

        _logger.LogDebug("Built transaction context {TransactionId} for {OperationType} {Amount} {Currency}",
            context.TransactionId, context.OperationType, context.Amount, context.Currency);

        return Task.FromResult(context);
    }

    private TransactionContext BuildFromDictionary(IDictionary<string, object?> dict)
    {
        var ctx = new TransactionContext();
        if (dict.TryGetValue("TransactionId", out var tid) && tid is string tidStr) ctx.TransactionId = tidStr;
        if (dict.TryGetValue("CorrelationId", out var cid) && cid is string cidStr) ctx.CorrelationId = cidStr;
        if (dict.TryGetValue("IdempotencyKey", out var ik) && ik is string ikStr) ctx.IdempotencyKey = ikStr;
        if (dict.TryGetValue("OperationType", out var ot) && ot is string otStr) ctx.OperationType = otStr;
        if (dict.TryGetValue("Currency", out var cur) && cur is string curStr) ctx.Currency = curStr;
        if (dict.TryGetValue("Amount", out var amt) && amt is decimal amtDec) ctx.Amount = amtDec;
        if (dict.TryGetValue("SourceVaultId", out var svid) && svid is string svidStr) ctx.SourceVaultId = svidStr;
        if (dict.TryGetValue("SourceAccountId", out var said) && said is string saidStr) ctx.SourceAccountId = saidStr;
        if (dict.TryGetValue("DestinationVaultId", out var dvid) && dvid is string dvidStr) ctx.DestinationVaultId = dvidStr;
        if (dict.TryGetValue("DestinationAccountId", out var daid) && daid is string daidStr) ctx.DestinationAccountId = daidStr;
        if (dict.TryGetValue("CounterpartyId", out var cpid) && cpid is string cpidStr) ctx.CounterpartyId = cpidStr;
        if (dict.TryGetValue("CorridorCode", out var cc) && cc is string ccStr) ctx.CorridorCode = ccStr;
        if (dict.TryGetValue("PaymentRail", out var pr) && pr is string prStr) ctx.PaymentRail = prStr;
        if (dict.TryGetValue("SettlementMethod", out var sm) && sm is string smStr) ctx.SettlementMethod = smStr;
        return ctx;
    }

    private TransactionContext BuildFromObject(object request)
    {
        var ctx = new TransactionContext();
        var type = request.GetType();

        // Use reflection for generic request mapping
        foreach (var prop in type.GetProperties())
        {
            var value = prop.GetValue(request);
            if (value == null) continue;

            switch (prop.Name)
            {
                case "TransactionId" or "Id" when value is string s: ctx.TransactionId = s; break;
                case "CorrelationId" when value is string s: ctx.CorrelationId = s; break;
                case "IdempotencyKey" when value is string s: ctx.IdempotencyKey = s; break;
                case "OperationType" or "Type" when value is string s: ctx.OperationType = s; break;
                case "Currency" or "CurrencyCode" when value is string s: ctx.Currency = s; break;
                case "Amount" when value is decimal d: ctx.Amount = d; break;
                case "Amount" when value is double dbl: ctx.Amount = (decimal)dbl; break;
                case "SourceVaultId" or "FromVaultId" when value is string s: ctx.SourceVaultId = s; break;
                case "SourceAccountId" or "FromAccountId" when value is string s: ctx.SourceAccountId = s; break;
                case "DestinationVaultId" or "ToVaultId" when value is string s: ctx.DestinationVaultId = s; break;
                case "DestinationAccountId" or "ToAccountId" when value is string s: ctx.DestinationAccountId = s; break;
                case "CounterpartyId" when value is string s: ctx.CounterpartyId = s; break;
                case "CorridorCode" or "Corridor" when value is string s: ctx.CorridorCode = s; break;
                case "PaymentRail" or "Rail" when value is string s: ctx.PaymentRail = s; break;
                case "SettlementMethod" when value is string s: ctx.SettlementMethod = s; break;
                case "CounterpartyBic" or "Bic" when value is string s: ctx.CounterpartyBic = s; break;
                case "CounterpartyName" when value is string s: ctx.CounterpartyName = s; break;
                case "CounterpartyCountry" when value is string s: ctx.CounterpartyCountry = s; break;
                case "Channel" when value is string s: ctx.Channel = s; break;
                case "SourceSystem" when value is string s: ctx.SourceSystem = s; break;
                case "SourceWalletId" or "SourceWalletAddress" when value is string s: ctx.SourceWalletAddress = s; break;
                case "DestinationWalletId" or "DestinationWalletAddress" when value is string s: ctx.DestinationWalletAddress = s; break;
                case "SourceLedgerId" when value is string s: ctx.SourceLedgerId = s; break;
                case "DestinationLedgerId" when value is string s: ctx.DestinationLedgerId = s; break;
                case "TreasuryPoolId" when value is string s: ctx.TreasuryPoolId = s; break;
                case "ReservePoolId" when value is string s: ctx.ReservePoolId = s; break;
                case "CollateralVaultId" when value is string s: ctx.CollateralVaultId = s; break;
                case "CollateralAmount" when value is decimal d: ctx.CollateralAmount = d; break;
                case "KoreId" when value is string s: ctx.KoreId = s; break;
                case "Uetr" when value is string s: ctx.Uetr = s; break;
                case "ActorUserId" when value is string s: ctx.ActorUserId = s; break;
                case "ActorServiceId" when value is string s: ctx.ActorServiceId = s; break;
            }
        }

        return ctx;
    }
}
