// IChainAnchorSubmitter.cs
// Real on-chain anchoring contract. Implementations MUST submit a transaction to a
// live chain and return the receipt values. Returning null means the anchor did not
// land - callers fail closed and must never synthesise a hash in its place.

using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.FinancialTruthEnforcement.Interfaces;

/// <summary>Receipt values from a confirmed on-chain anchor transaction.</summary>
public sealed record ChainAnchorResult(
    string TxHash,
    long BlockNumber,
    int Confirmations,
    string Network);

public interface IChainAnchorSubmitter
{
    /// <summary>
    /// Submit <paramref name="anchorHashHex"/> to the chain and wait for the receipt.
    /// Returns null if the transaction did not confirm - never a synthesised value.
    /// </summary>
    Task<ChainAnchorResult?> SubmitAnchorAsync(
        string anchorHashHex,
        string transactionId,
        CancellationToken ct = default);
}
