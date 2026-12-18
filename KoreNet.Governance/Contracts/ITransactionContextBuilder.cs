using KoreNet.Governance.Models;

namespace KoreNet.Governance.Contracts;

/// <summary>
/// Builds a TransactionContext from various request types for governance evaluation.
/// </summary>
public interface ITransactionContextBuilder
{
    /// <summary>Build a transaction context from a generic request object.</summary>
    Task<TransactionContext> BuildAsync(object request, CancellationToken cancellationToken = default);

    /// <summary>Build a transaction context from explicit parameters.</summary>
    Task<TransactionContext> BuildAsync(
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
        CancellationToken cancellationToken = default);
}
