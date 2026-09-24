namespace MoneySupply.Module.Services;

/// <summary>
/// Unified Money Supply (M0-M4) service managed by Great Wall.AI for real-time liquidity sculpting.
/// Treats the entire monetary hierarchy as a fluid spectrum with Atomic Token representations.
/// </summary>
public interface IMoneySupplyService
{
    // Layer State Management
    Task<LayerState> GetLayerStateAsync(string layer, string currency, CancellationToken ct = default);
    Task<AggregateSupplyState> GetAllLayerStatesAsync(string currency, CancellationToken ct = default);

    // Atomic Token Operations (M0 & M1 High-Velocity Core)
    Task<MintResult> MintAtomicTokensAsync(MintRequest request, CancellationToken ct = default);
    Task<BurnResult> BurnAtomicTokensAsync(BurnRequest request, CancellationToken ct = default);

    // Cross-Layer Transfers
    Task<LayerTransferResult> TransferBetweenLayersAsync(LayerTransferRequest request, CancellationToken ct = default);

    // Great Wall.AI Liquidity Sculpting
    Task<SculptingResult> ExecuteLiquiditySculptingAsync(SculptingRequest request, CancellationToken ct = default);

    // Metrics & Analytics
    Task<VelocityMetrics> GetVelocityMetricsAsync(string layer, string currency, string period, CancellationToken ct = default);
    Task<MultiplierEffect> GetMultiplierEffectAsync(string baseLayer, string targetLayer, string currency, CancellationToken ct = default);

    // Reconciliation
    Task<ReconciliationResult> ReconcileSupplyAsync(string currency, string lickSignature, long lickTimestamp, CancellationToken ct = default);

    // Health
    Task<MoneySupplyHealthResult> GetHealthAsync(CancellationToken ct = default);
}

// === Layer State Types ===

public record LayerState(
    string Layer,
    decimal TotalSupply,
    decimal CirculatingSupply,
    decimal ReservedSupply,
    decimal Velocity,
    decimal Multiplier,
    string Currency,
    DateTime LastUpdated);

public record AggregateSupplyState(
    IEnumerable<LayerState> Layers,
    decimal AggregateSupply,
    decimal AggregateVelocity,
    DateTime Timestamp);

// === Mint/Burn Types ===

public record MintRequest(
    string Layer,
    decimal Amount,
    string Currency,
    string RecipientVault,
    string AuthorizationId,
    string LickSignature,
    long LickTimestamp);

public record MintResult(
    bool Success,
    string? MintId,
    decimal AmountMinted,
    string? TxHash,
    decimal NewTotalSupply,
    string? ErrorMessage);

public record BurnRequest(
    string Layer,
    decimal Amount,
    string Currency,
    string SourceVault,
    string Reason,
    string AuthorizationId,
    string LickSignature,
    long LickTimestamp);

public record BurnResult(
    bool Success,
    string? BurnId,
    decimal AmountBurned,
    string? TxHash,
    decimal NewTotalSupply,
    string? ErrorMessage);

// === Layer Transfer Types ===

public record LayerTransferRequest(
    string SourceLayer,
    string TargetLayer,
    decimal Amount,
    string Currency,
    string Reason,
    string LickSignature,
    long LickTimestamp);

public record LayerTransferResult(
    bool Success,
    string? TransferId,
    decimal AmountTransferred,
    string? TxHash,
    decimal SourceNewSupply,
    decimal TargetNewSupply,
    string? ErrorMessage);

// === Great Wall.AI Sculpting Types ===

public record SculptingRequest(
    string TargetLayer,
    string SculptingMode,
    decimal TargetVelocity,
    string Currency,
    Dictionary<string, string> Parameters,
    string LickSignature,
    long LickTimestamp);

public record SculptingResult(
    bool Success,
    string? SculptingId,
    string Mode,
    IEnumerable<SculptingAction> ActionsTaken,
    string? TxHash,
    string? ErrorMessage);

public record SculptingAction(
    string ActionType,
    string Layer,
    decimal Amount,
    string Direction,
    string Reason);

// === Metrics Types ===

public record VelocityMetrics(
    string Layer,
    decimal CurrentVelocity,
    decimal AverageVelocity,
    decimal PeakVelocity,
    string Period,
    DateTime Timestamp);

public record MultiplierEffect(
    string BaseLayer,
    string TargetLayer,
    decimal Multiplier,
    decimal EffectiveSupplyExpansion,
    DateTime CalculatedAt);

// === Reconciliation Types ===

public record ReconciliationResult(
    bool Success,
    string? ReconciliationId,
    IEnumerable<LayerReconciliation> LayerResults,
    decimal AggregateDiscrepancy,
    string? TxHash,
    string? ErrorMessage);

public record LayerReconciliation(
    string Layer,
    decimal ExpectedSupply,
    decimal ActualSupply,
    decimal Discrepancy,
    bool Reconciled);

// === Health Types ===

public record MoneySupplyHealthResult(
    bool IsHealthy,
    string Version,
    string Module,
    bool ProductionReady,
    DateTime Timestamp);
