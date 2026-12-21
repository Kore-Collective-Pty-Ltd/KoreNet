namespace Stp.Module.Models;

/// <summary>Supported execution rails (handoff routeEngine.supportedAdapters).</summary>
public static class StpRails
{
    public const string USETTLE = "USETTLE";
    public const string ISO20022 = "ISO20022";
    public const string DLT = "DLT";
    public const string ACH = "ACH";
    public const string FEDWIRE = "FEDWIRE";
    public const string EFT = "EFT";
    public const string PAYSHAP = "PAYSHAP";
    public const string SAMOS_RTGS = "SAMOS_RTGS";
    public const string SWIFT_CBPR_PLUS = "SWIFT_CBPR_PLUS";
    public const string BANK_BOOK_TRANSFER = "BANK_BOOK_TRANSFER";
    public const string APPROVED_PARTNER_BANK = "APPROVED_PARTNER_BANK";

    public static readonly string[] All =
    [
        USETTLE, ISO20022, DLT, ACH, FEDWIRE, EFT, PAYSHAP, SAMOS_RTGS,
        SWIFT_CBPR_PLUS, BANK_BOOK_TRANSFER, APPROVED_PARTNER_BANK
    ];

    public static bool IsSupported(string rail) => All.Contains(rail);

    /// <summary>
    /// Rails whose FINAL requires a verified bank-issued acknowledgement or
    /// independently proven external settlement. USETTLE settles on the
    /// internal book; DLT settles on chain finality evidence — neither waits
    /// on a bank ack.
    /// </summary>
    public static bool RequiresBankSideEvidence(string? rail) =>
        !string.Equals(rail, USETTLE, StringComparison.OrdinalIgnoreCase) &&
        !string.Equals(rail, DLT, StringComparison.OrdinalIgnoreCase);
}

/// <summary>
/// Route certification evidence required before STP is enabled on a route.
/// A route that has not passed certification is DISABLED — transfers are never
/// held for it; they simply cannot select it.
/// </summary>
public sealed record RouteCertification
{
    /// <summary>Institution + regulatory identity verified.</summary>
    public bool InstitutionVerified { get; init; }

    /// <summary>Settlement-account ownership verified.</summary>
    public bool SettlementAccountVerified { get; init; }

    /// <summary>Credentials, signing authority and routing identifiers verified.</summary>
    public bool CredentialsVerified { get; init; }

    /// <summary>Authenticated-connectivity test passed.</summary>
    public bool ConnectivityPassed { get; init; }

    /// <summary>Payment, rejection, timeout, idempotency, reconciliation and recovery tests passed.</summary>
    public bool BehaviourTestsPassed { get; init; }

    /// <summary>Required governance approval recorded.</summary>
    public bool GovernanceApproved { get; init; }

    public bool Certified =>
        InstitutionVerified && SettlementAccountVerified && CredentialsVerified &&
        ConnectivityPassed && BehaviourTestsPassed && GovernanceApproved;
}

/// <summary>A route = rail + provider pair with enablement state.</summary>
public sealed class RouteEntry
{
    public required string Rail { get; init; }
    public required string Provider { get; init; }

    /// <summary>Route is administratively enabled.</summary>
    public bool Enabled { get; set; }

    /// <summary>Certification record. STP is only permitted when Certified.</summary>
    public RouteCertification Certification { get; init; } = new();

    /// <summary>Currencies/destinations the route may serve (empty = all).</summary>
    public HashSet<string> SupportedCurrencies { get; init; } = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Failover priority: lower = preferred equivalent route.</summary>
    public int Priority { get; init; }

    /// <summary>STP permitted iff enabled AND certified.</summary>
    public bool StpPermitted => Enabled && Certification.Certified;
}

/// <summary>Route registry — deployment/capability gate, not a transfer gate.</summary>
public interface IRouteRegistry
{
    IReadOnlyList<RouteEntry> GetRoutes();
    RouteEntry? Get(string rail, string provider);
    void Upsert(RouteEntry route);
    void Disable(string rail, string provider);
}

public sealed class InMemoryRouteRegistry : IRouteRegistry
{
    private readonly object _lock = new();
    private readonly Dictionary<string, RouteEntry> _routes = new(StringComparer.OrdinalIgnoreCase);

    private static string Key(string rail, string provider) => $"{rail}/{provider}";

    public IReadOnlyList<RouteEntry> GetRoutes()
    {
        lock (_lock) return _routes.Values.OrderBy(r => r.Priority).ToList();
    }

    public RouteEntry? Get(string rail, string provider)
    {
        lock (_lock) return _routes.TryGetValue(Key(rail, provider), out var r) ? r : null;
    }

    public void Upsert(RouteEntry route)
    {
        lock (_lock) _routes[Key(route.Rail, route.Provider)] = route;
    }

    public void Disable(string rail, string provider)
    {
        lock (_lock)
        {
            if (_routes.TryGetValue(Key(rail, provider), out var r))
                r.Enabled = false;
        }
    }
}
