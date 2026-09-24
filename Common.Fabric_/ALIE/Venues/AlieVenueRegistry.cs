using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ALIE.Venues;

public interface IAlieVenueRegistry
{
    IReadOnlyCollection<IAlieVenueAdapter> All { get; }

    /// <summary>Returns null for an unknown venue code; callers must refuse rather than pick a default.</summary>
    IAlieVenueAdapter? Resolve(string venueCode);
}

/// <summary>
/// The venues ALIE may route to. Dealer codes match the counterparty names in the objective's
/// counterparty_limits, because the PEP caps notional per counterparty by that same code -- a venue
/// registered under a code with no limit would trade uncapped.
/// </summary>
public sealed class AlieVenueRegistry : IAlieVenueRegistry
{
    // Bilateral dealer counterparties.
    private static readonly string[] Dealers =
    {
        "JPMORGAN",
        "GOLDMAN",
        "BARCLAYS",
        "HSBC",
        "STANDARD-BANK",
        "LLOYDS"
    };

    // Multi-dealer platforms for this asset class.
    private static readonly string[] Platforms =
    {
        "TRADEWEB",
        "MARKETAXESS",
        "BLOOMBERG"
    };

    private readonly Dictionary<string, IAlieVenueAdapter> _adapters;

    public AlieVenueRegistry(IConfiguration configuration, ILoggerFactory loggerFactory)
    {
        ArgumentNullException.ThrowIfNull(configuration);
        ArgumentNullException.ThrowIfNull(loggerFactory);

        var logger = loggerFactory.CreateLogger<AlieSessionVenueAdapter>();
        _adapters = new Dictionary<string, IAlieVenueAdapter>(StringComparer.OrdinalIgnoreCase);

        foreach (var code in Dealers)
            _adapters[code] = new AlieSessionVenueAdapter(code, AlieVenueKind.Dealer, configuration, logger);

        foreach (var code in Platforms)
            _adapters[code] = new AlieSessionVenueAdapter(code, AlieVenueKind.Platform, configuration, logger);
    }

    public IReadOnlyCollection<IAlieVenueAdapter> All => _adapters.Values;

    public IAlieVenueAdapter? Resolve(string venueCode) =>
        string.IsNullOrWhiteSpace(venueCode) ? null
        : _adapters.TryGetValue(venueCode, out var adapter) ? adapter
        : null;
}
