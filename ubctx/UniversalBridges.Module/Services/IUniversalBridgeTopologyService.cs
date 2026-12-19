namespace UniversalBridges.Module.Services;

/// <summary>
/// Universal bridge topology — the routing layer of the KoreChain universal package.
///
/// A single KoreBridge links exactly two networks (one-to-one). This service composes
/// the full set of those links into a graph so that any network can reach any other
/// network: directly where a pair link exists, or over a multi-hop path across several
/// links where it does not (many-to-many, "omniversal").
///
/// Every hop is gated on the universal validator set behind that link — a hop whose
/// bridge is not active, or whose validator consensus is not met, is not routable.
/// This service never moves value itself; execution is handed to the workflow engine.
/// </summary>
public interface IUniversalBridgeTopologyService
{
    // ── Networks & topology ───────────────────────────────────────────────────

    /// <summary>Every network reachable through at least one bridge link.</summary>
    Task<IReadOnlyList<NetworkNodeDto>> GetNetworksAsync(string correlationId, CancellationToken ct = default);

    /// <summary>The full omniversal mesh: all networks and the links between them.</summary>
    Task<OmniversalTopologyDto> GetTopologyAsync(string correlationId, CancellationToken ct = default);

    /// <summary>The one-to-one links directly joining two networks, in either direction.</summary>
    Task<IReadOnlyList<NetworkLinkDto>> GetDirectLinksAsync(
        string networkA, string networkB, string correlationId, CancellationToken ct = default);

    // ── Routing ───────────────────────────────────────────────────────────────

    /// <summary>
    /// All routes carrying the requested asset and amount from one network to another,
    /// direct first, then multi-hop. Returns empty when the pair is unreachable.
    /// </summary>
    Task<IReadOnlyList<UniversalRouteDto>> FindRoutesAsync(
        RouteSearchRequestDto request, CancellationToken ct = default);

    /// <summary>Total fee and confirmation cost of a route, summed hop by hop.</summary>
    Task<RouteQuoteDto> QuoteRouteAsync(
        UniversalRouteDto route, string assetSymbol, decimal amount, string correlationId, CancellationToken ct = default);

    /// <summary>
    /// Validator and liquidity readiness of every hop. Fails closed: a hop whose
    /// consensus or status cannot be established is reported unroutable, never assumed ready.
    /// </summary>
    Task<RouteValidationDto> ValidateRouteAsync(
        UniversalRouteDto route, string assetSymbol, decimal amount, string correlationId, CancellationToken ct = default);

    // ── Execution hand-off ────────────────────────────────────────────────────

    /// <summary>
    /// Hands a validated route to the workflow engine, which owns approvals and the
    /// per-hop transfers. Returns the workflow instance that now owns the movement.
    /// This service performs no transfer of its own.
    /// </summary>
    Task<RouteExecutionHandoffDto> StartRouteExecutionAsync(
        StartRouteExecutionRequestDto request, CancellationToken ct = default);
}

// ── DTOs ─────────────────────────────────────────────────────────────────────

/// <summary>A network participating in the mesh, with its direct-link degree.</summary>
public record NetworkNodeDto(
    string NetworkId,
    int LinkCount,
    int ActiveLinkCount,
    IReadOnlyList<string> DirectlyReachableNetworks);

/// <summary>One bridge, i.e. one one-to-one link between two networks.</summary>
public record NetworkLinkDto(
    string BridgeId,
    string BridgeName,
    string SourceNetwork,
    string TargetNetwork,
    string BridgeType,
    string State,
    bool IsActive,
    int RequiredConfirmations,
    decimal MinTransfer,
    decimal MaxTransfer,
    IReadOnlyList<string> SupportedAssets);

/// <summary>The whole mesh. <paramref name="IsFullyConnected"/> is true when every network can reach every other.</summary>
public record OmniversalTopologyDto(
    IReadOnlyList<NetworkNodeDto> Networks,
    IReadOnlyList<NetworkLinkDto> Links,
    int NetworkCount,
    int LinkCount,
    int ActiveLinkCount,
    bool IsFullyConnected,
    DateTimeOffset AsOf);

public record RouteSearchRequestDto(
    string FromNetwork,
    string ToNetwork,
    string AssetSymbol,
    decimal Amount,
    string CorrelationId,
    int MaxHops = 4,
    int MaxRoutes = 10);

/// <summary>A path across the mesh. One hop is a direct link; more than one is an omniversal route.</summary>
public record UniversalRouteDto(
    string RouteId,
    string FromNetwork,
    string ToNetwork,
    IReadOnlyList<RouteHopDto> Hops,
    int HopCount,
    bool IsDirect,
    IReadOnlyList<string> NetworkPath);

public record RouteHopDto(
    int Sequence,
    string BridgeId,
    string FromNetwork,
    string ToNetwork,
    int RequiredConfirmations);

public record RouteQuoteDto(
    string RouteId,
    string AssetSymbol,
    decimal Amount,
    decimal TotalFee,
    string FeeCurrency,
    int TotalConfirmations,
    IReadOnlyList<HopQuoteDto> HopQuotes,
    DateTimeOffset QuotedAt);

public record HopQuoteDto(
    int Sequence,
    string BridgeId,
    decimal Fee,
    decimal FeePercent,
    string FeeCurrency);

public record RouteValidationDto(
    string RouteId,
    bool IsRoutable,
    IReadOnlyList<HopValidationDto> HopValidations,
    IReadOnlyList<string> BlockingReasons,
    DateTimeOffset ValidatedAt);

public record HopValidationDto(
    int Sequence,
    string BridgeId,
    bool IsRoutable,
    string BridgeState,
    int TotalValidators,
    int ActiveValidators,
    int RequiredSignatures,
    bool ConsensusMet,
    decimal AvailableLiquidity,
    string? BlockingReason);

public record StartRouteExecutionRequestDto(
    UniversalRouteDto Route,
    string AssetSymbol,
    decimal Amount,
    string SourceAddress,
    string TargetAddress,
    string InitiatedBy,
    string CorrelationId,
    string IdempotencyKey);

public record RouteExecutionHandoffDto(
    string WorkflowId,
    string RouteId,
    int HopCount,
    string Status,
    string CorrelationId,
    DateTimeOffset StartedAt);

/// <summary>Raised when topology or routing state cannot be established, so no route may be assumed viable.</summary>
public class UniversalBridgeTopologyException : Exception
{
    public UniversalBridgeTopologyException(string message) : base(message) { }

    public UniversalBridgeTopologyException(string message, Exception innerException)
        : base(message, innerException) { }
}
