namespace Common.Fabric.ALIE.Venues;

/// <summary>
/// An ALIE execution venue. This is an order-execution contract, distinct from the core-banking
/// posting adapters in KoreEcoSystem (ICoreAdapter), which cannot carry an order.
/// </summary>
public interface IAlieVenueAdapter
{
    /// <summary>Venue code as it appears in the objective's counterparty limits, e.g. JPMORGAN.</summary>
    string VenueCode { get; }

    AlieVenueKind Kind { get; }

    /// <summary>False until a real endpoint and credential reference are configured.</summary>
    bool IsConfigured { get; }

    Task<AlieVenueHealth> HealthCheckAsync(CancellationToken ct = default);

    Task<AlieVenueOrderAck> SubmitOrderAsync(AlieVenueOrder order, CancellationToken ct = default);

    Task<AlieVenueOrderAck> CancelOrderAsync(string venueOrderId, CancellationToken ct = default);
}

public enum AlieVenueKind
{
    /// <summary>Bilateral dealer counterparty reached over its own session.</summary>
    Dealer,

    /// <summary>Multi-dealer platform that aggregates counterparties.</summary>
    Platform
}

public sealed class AlieVenueOrder
{
    public string ExecutionId { get; init; } = string.Empty;
    public string ObjectiveId { get; init; } = string.Empty;
    public string DecisionId { get; init; } = string.Empty;
    public string Instrument { get; init; } = string.Empty;
    public string Side { get; init; } = string.Empty;
    public double Notional { get; init; }
    public string TimeInForce { get; init; } = string.Empty;

    /// <summary>
    /// The counterparty the PEP approved credit against. On a Platform venue the adapter must
    /// constrain the fill to this party; on a Dealer venue it equals the venue code.
    /// </summary>
    public string ExecutingCounterparty { get; init; } = string.Empty;

    /// <summary>Carried to the venue so a retry cannot double-submit.</summary>
    public string ClientOrderId { get; init; } = string.Empty;
}

public sealed class AlieVenueOrderAck
{
    public bool Accepted { get; init; }
    public string VenueOrderId { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public double FilledNotional { get; init; }
    public double AveragePrice { get; init; }
    public string? RejectReason { get; init; }
}

public sealed record AlieVenueHealth(bool Healthy, string VenueCode, string? Detail);

/// <summary>Raised when a venue is reachable in code but has no real session behind it.</summary>
public sealed class AlieVenueNotConnectedException : Exception
{
    public AlieVenueNotConnectedException(string venueCode, string detail)
        : base($"Venue '{venueCode}' is not connected: {detail}") => VenueCode = venueCode;

    public string VenueCode { get; }
}
