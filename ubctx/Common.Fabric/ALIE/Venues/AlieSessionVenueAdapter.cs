using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ALIE.Venues;

/// <summary>
/// Session-based venue adapter covering both the bilateral dealers and the multi-dealer platforms.
/// The wire protocol for this asset class is the same across them, so they differ only by session
/// configuration; a class per venue would be six copies of one body.
///
/// Fail-closed: a venue is configured only when it has an endpoint, both session identifiers and a
/// credential *reference*. Credentials themselves are never read here and never held in config --
/// CredentialSecretName names a Key Vault secret that the session layer resolves via Workload
/// Identity. Until that session layer exists, submitting throws rather than reporting a fill.
/// </summary>
public class AlieSessionVenueAdapter : IAlieVenueAdapter
{
    private readonly ILogger _logger;
    private readonly string? _endpoint;
    private readonly string? _senderCompId;
    private readonly string? _targetCompId;
    private readonly string? _credentialSecretName;

    public AlieSessionVenueAdapter(string venueCode, AlieVenueKind kind, IConfiguration configuration, ILogger logger)
    {
        VenueCode = venueCode ?? throw new ArgumentNullException(nameof(venueCode));
        Kind = kind;
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));

        var section = configuration.GetSection($"Alie:Venues:{venueCode}");
        _endpoint = section["Endpoint"];
        _senderCompId = section["SenderCompId"];
        _targetCompId = section["TargetCompId"];
        _credentialSecretName = section["CredentialSecretName"];
    }

    public string VenueCode { get; }

    public AlieVenueKind Kind { get; }

    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(_endpoint) &&
        !string.IsNullOrWhiteSpace(_senderCompId) &&
        !string.IsNullOrWhiteSpace(_targetCompId) &&
        !string.IsNullOrWhiteSpace(_credentialSecretName);

    public Task<AlieVenueHealth> HealthCheckAsync(CancellationToken ct = default)
    {
        if (!IsConfigured)
            return Task.FromResult(new AlieVenueHealth(false, VenueCode,
                $"Not configured. Set Alie:Venues:{VenueCode} Endpoint, SenderCompId, TargetCompId and CredentialSecretName."));

        // Configuration being present is not the same as a live session; say so rather than imply one.
        return Task.FromResult(new AlieVenueHealth(false, VenueCode,
            "Configured, but no session transport is connected. Orders are refused."));
    }

    public Task<AlieVenueOrderAck> SubmitOrderAsync(AlieVenueOrder order, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(order);

        // Checked ahead of the connectivity refusal so it still holds once a transport exists: a
        // platform fill against an unnamed party is exposure the PEP never approved.
        if (Kind == AlieVenueKind.Platform && string.IsNullOrWhiteSpace(order.ExecutingCounterparty))
            throw new InvalidOperationException(
                $"Venue '{VenueCode}' is a multi-dealer platform; the order must name the executing counterparty the PEP approved credit against.");

        _logger.LogWarning(
            "Order refused for venue {Venue}: no session transport connected. execution={ExecutionId} instrument={Instrument} notional={Notional}",
            VenueCode, order.ExecutionId, order.Instrument, order.Notional);

        throw new AlieVenueNotConnectedException(VenueCode, IsConfigured
            ? "session transport is not connected; a dealer session must be established before orders can be sent."
            : $"not configured. Set Alie:Venues:{VenueCode} Endpoint, SenderCompId, TargetCompId and CredentialSecretName.");
    }

    public Task<AlieVenueOrderAck> CancelOrderAsync(string venueOrderId, CancellationToken ct = default)
    {
        throw new AlieVenueNotConnectedException(VenueCode,
            "session transport is not connected; there is no venue-side order to cancel.");
    }
}
