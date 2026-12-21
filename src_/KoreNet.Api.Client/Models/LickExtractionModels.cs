using System.Globalization;
using System.Text.Json.Serialization;

namespace KoreNet.Api.Client.Models;

/// <summary>Caller-supplied whitelist and audit metadata for a LICK extraction payout.</summary>
public sealed record LickExtractionWhitelistInput
{
    public required string DestinationLabel { get; init; }
    public string? Memo { get; init; }
    public string? RequestedBy { get; init; }
}

/// <summary>
/// Production request schema for POST /api/transfer/lick-extraction.
/// Amount is serialized as a fixed-scale decimal string (no floating point on the wire).
/// </summary>
public sealed class LickExtractionRequest
{
    public string VaultId { get; set; } = string.Empty;
    public string Asset { get; set; } = "USDT";
    public decimal Amount { get; set; }
    public int Decimals { get; set; } = 6;
    public string ExtractionType { get; set; } = string.Empty;
    public string[] Signers { get; set; } = Array.Empty<string>();
    public string DestinationAddress { get; set; } = string.Empty;
    public string DestinationLabel { get; set; } = string.Empty;
    public string WhitelistProofId { get; set; } = string.Empty;
    public string? Memo { get; set; }
    public string RequestedBy { get; set; } = string.Empty;
    public string CorrelationId { get; set; } = string.Empty;
    public QuorumSignatureSetReference? QuorumSignatureSet { get; set; }

    public static LickExtractionRequest CreateUsdtExtraction(
        string vaultId,
        decimal amount,
        int decimals,
        string destinationAddress,
        string destinationLabel,
        string whitelistProofId,
        string? memo,
        string requestedBy,
        string correlationId,
        string extractionType,
        IReadOnlyList<string> signers,
        QuorumSignatureSetReference? quorumSignatureSet = null) =>
        new()
        {
            VaultId = vaultId,
            Asset = "USDT",
            Amount = amount,
            Decimals = decimals,
            ExtractionType = extractionType,
            Signers = signers.ToArray(),
            DestinationAddress = destinationAddress,
            DestinationLabel = destinationLabel,
            WhitelistProofId = whitelistProofId,
            Memo = memo,
            RequestedBy = requestedBy,
            CorrelationId = correlationId,
            QuorumSignatureSet = quorumSignatureSet
        };
}

/// <summary>Optional reference to a pre-authorized 4-signatory quorum signature set.</summary>
public sealed class QuorumSignatureSetReference
{
    public string SetId { get; set; } = string.Empty;
    public IReadOnlyList<string>? SignerIds { get; set; }
}

/// <summary>Response from POST /api/transfer/lick-extraction.</summary>
public sealed class LickExtractionResponse
{
    public bool Success { get; set; }
    public string TransferId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string? Error { get; set; }
    public string? Message { get; set; }
    public string? BlockchainTxId { get; set; }
    public string? ExtractionResult { get; set; }

    [JsonExtensionData]
    public Dictionary<string, object>? AdditionalProperties { get; set; }

    public string ResolveTrackingId() =>
        !string.IsNullOrWhiteSpace(TransferId) ? TransferId :
        !string.IsNullOrWhiteSpace(Uetr) ? Uetr! :
        string.Empty;
}

/// <summary>Response from GET /api/transfer/status/{id}.</summary>
public sealed class TransferStatusResponse
{
    public string TransferId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime CreatedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public string? Error { get; set; }

    [JsonExtensionData]
    public Dictionary<string, object>? AdditionalProperties { get; set; }
}

/// <summary>Request for POST /api/transfer/liquidity-bridge-crypto-transfer (on-chain USDT payout).</summary>
public sealed class LiquidityBridgeCryptoTransferRequest
{
    public string SourceBridge { get; set; } = string.Empty;
    public string Currency { get; set; } = "USDT";
    public string Network { get; set; } = "ERC20";
    public decimal Amount { get; set; }
    public string ToAddress { get; set; } = string.Empty;
    public bool ApprovedExecution { get; set; } = true;
    public string[] Signers { get; set; } = Array.Empty<string>();
}

/// <summary>Response from liquidity bridge crypto transfer (includes blockchain tx when successful).</summary>
public sealed class LiquidityBridgeCryptoTransferResponse
{
    public bool Success { get; set; }
    public string TransferId { get; set; } = string.Empty;
    public string? BlockchainTxId { get; set; }
    public string? Error { get; set; }
    public string? Message { get; set; }

    [JsonExtensionData]
    public Dictionary<string, object>? AdditionalProperties { get; set; }
}

/// <summary>Structured outcome: initiation response plus first status snapshot.</summary>
public sealed record LickExtractionInitiationResult
{
    public required string CorrelationId { get; init; }
    public required string TrackingId { get; init; }
    public required LickExtractionResponse Initiated { get; init; }
    public required TransferStatusResponse InitialStatus { get; init; }
    public LiquidityBridgeCryptoTransferResponse? WalletPayout { get; init; }
}
