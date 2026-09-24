namespace GenesisBlock07.Module.Services;

/// <summary>
/// Sovereign Genesis Block 07 service - Day Zero anchor for the unified global ledger.
/// Manages the restricted, high-authority signatory chain for the private financial operating system.
/// </summary>
public interface IGenesisBlock07Service
{
    // Genesis Block Operations
    Task<GenesisBlockResult> CreateGenesisBlockAsync(CreateGenesisBlockRequest request, CancellationToken ct = default);
    Task<SealEpochResult> SealGenesisEpochAsync(SealEpochRequest request, CancellationToken ct = default);
    Task<GenesisStateInfo> GetGenesisStateAsync(string epochId, CancellationToken ct = default);

    // Signatory Chain Management
    Task<SignatoryRegistrationResult> RegisterSignatoryAsync(RegisterSignatoryRequest request, CancellationToken ct = default);
    Task<AuthorizationResult> AuthorizeOperationAsync(AuthorizeOperationRequest request, CancellationToken ct = default);
    Task<IEnumerable<SignatoryRecord>> GetSignatoriesAsync(string epochId, CancellationToken ct = default);

    // Ledger Anchoring
    Task<LedgerAnchorResult> AnchorToLedgerAsync(LedgerAnchorRequest request, CancellationToken ct = default);
    Task<LedgerAnchorInfo> GetLedgerAnchorAsync(string epochId, string layer, CancellationToken ct = default);

    // Money Supply Layer Initialization
    Task<MoneySupplyLayerResult> InitializeMoneySupplyLayerAsync(InitializeMoneySupplyLayerRequest request, CancellationToken ct = default);
    Task<IEnumerable<MoneySupplyLayerInfo>> GetMoneySupplyLayersAsync(string epochId, CancellationToken ct = default);

    // Health
    Task<GenesisHealthResult> GetHealthAsync(CancellationToken ct = default);
}

// === Genesis Block Types ===

public record CreateGenesisBlockRequest(
    string BlockId,
    string CommanderAddress,
    string OperatorAddress,
    string TreasurerAddress,
    string Network,
    string LickSignature,
    long LickTimestamp,
    Dictionary<string, string> Metadata);

public record GenesisBlockResult(
    bool Success,
    string? GenesisBlockHash,
    string? EpochId,
    string? AnchorTxHash,
    string? KoreId,
    DateTime CreatedAt,
    string? ErrorMessage);

// === Epoch Sealing Types ===

public record SealEpochRequest(
    string EpochId,
    string CommanderSignature,
    string OperatorSignature,
    string TreasurerSignature,
    string LickSignature,
    long LickTimestamp);

public record SealEpochResult(
    bool Success,
    string? SealHash,
    string? FinalityProof,
    string? AnchorTxHash,
    DateTime SealedAt,
    string? ErrorMessage);

// === Signatory Types ===

public record RegisterSignatoryRequest(
    string EpochId,
    string SignatoryAddress,
    string Role,
    string PublicKey,
    string LickSignature,
    long LickTimestamp);

public record SignatoryRegistrationResult(
    bool Success,
    string? SignatoryId,
    string? RegistrationTxHash,
    string? ErrorMessage);

public record SignatoryRecord(
    string SignatoryId,
    string Address,
    string Role,
    string PublicKey,
    bool HasSigned,
    DateTime RegisteredAt);

// === Authorization Types ===

public record AuthorizeOperationRequest(
    string EpochId,
    string OperationType,
    string OperationPayload,
    IEnumerable<string> SignatorySignatures,
    string LickSignature,
    long LickTimestamp);

public record AuthorizationResult(
    bool Success,
    string? AuthorizationId,
    string? OperationTxHash,
    int SignaturesCollected,
    int SignaturesRequired,
    bool FullyAuthorized,
    string? ErrorMessage);

// === Ledger Anchor Types ===

public record LedgerAnchorRequest(
    string EpochId,
    string Layer,
    string DataHash,
    string LickSignature,
    long LickTimestamp);

public record LedgerAnchorResult(
    bool Success,
    string? AnchorHash,
    string? AnchorTxHash,
    DateTime AnchoredAt,
    string? ErrorMessage);

public record LedgerAnchorInfo(
    string AnchorHash,
    string Layer,
    string AnchorTxHash,
    DateTime AnchoredAt);

// === Money Supply Layer Types ===

public record InitializeMoneySupplyLayerRequest(
    string EpochId,
    string Layer,
    decimal InitialSupply,
    string Currency,
    string LickSignature,
    long LickTimestamp);

public record MoneySupplyLayerResult(
    bool Success,
    string? LayerId,
    string? AnchorTxHash,
    decimal InitialSupply,
    string? ErrorMessage);

public record MoneySupplyLayerInfo(
    string LayerId,
    string Layer,
    decimal InitialSupply,
    decimal CurrentSupply,
    string Currency,
    DateTime InitializedAt);

// === Genesis State Types ===

public record GenesisStateInfo(
    string EpochId,
    string State,
    string? GenesisBlockHash,
    string? SealHash,
    int SignatoryCount,
    int RequiredSignatures,
    IEnumerable<SignatoryRecord> Signatories,
    Dictionary<string, string> LedgerAnchors,
    DateTime CreatedAt,
    DateTime? SealedAt);

// === Health Types ===

public record GenesisHealthResult(
    bool IsHealthy,
    string Version,
    string Module,
    bool ProductionReady,
    DateTime Timestamp);
