using System.Text.RegularExpressions;

namespace KoreNet.Common.Krpt;

/// <summary>
/// Guards CHAIN observations against presenting an unverified reference as an on-chain fact.
///
/// KoreNet has historically stored a local HMAC digest in a field called `tx_hash`
/// (NostroReconSettlementOrchestrator.GenerateTransactionHash), which is indistinguishable
/// from a real anchor at a glance - that naming is why settlement anchoring was believed to
/// work for so long while no settlement hash had ever reached the chain.
///
/// A KRPT handler cannot verify chain state: KoreNet.Common is a leaf project with no RPC.
/// So the rule enforced here is naming and non-assertion, not verification.
/// </summary>
public static partial class KrptChainEvidence
{
    /// <summary>Field names that assert "this is a chain transaction". Refused in a payload.</summary>
    private static readonly string[] AnchorClaimingNames =
        ["txhash", "tx_hash", "transactionhash", "transaction_hash", "anchorhash", "anchor_hash"];

    [GeneratedRegex(@"^0x[0-9a-fA-F]{64}$")]
    private static partial Regex TransactionHashShape { get; }

    /// <summary>
    /// True when the value has the SHAPE of a chain transaction hash. Shape is not proof of
    /// anchoring - a local digest hex-encodes identically.
    /// </summary>
    public static bool LooksLikeTransactionHash(string? value) =>
        value is not null && TransactionHashShape.IsMatch(value);

    public static string DescribeShape(string? value) =>
        string.IsNullOrEmpty(value) ? "absent"
        : LooksLikeTransactionHash(value) ? "transaction-hash-shaped-unverified"
        : "other";

    /// <summary>
    /// Fail-closed: throws when a payload names a field that asserts the reference is a chain
    /// transaction. A handler that has not verified the chain may not use that vocabulary.
    /// </summary>
    public static void AssertMakesNoAnchorClaim(string? payload, string triggerId)
    {
        if (string.IsNullOrEmpty(payload))
        {
            return;
        }

        foreach (var name in AnchorClaimingNames)
        {
            if (payload.Contains($"\"{name}\"", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    $"Refusing to emit a chain observation for '{triggerId}': the payload names " +
                    $"'{name}', which asserts an on-chain transaction this handler has not " +
                    "verified. Publish 'chainReference' with onChainVerified=false instead.");
            }
        }
    }
}
