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

    /// <param name="providedAdapters">
    /// Real transports, supplied by the host. Common.Fabric cannot reference a FIX engine, so a
    /// venue with a live session arrives here by injection and replaces its fail-closed placeholder.
    /// </param>
    public AlieVenueRegistry(
        IConfiguration configuration,
        ILoggerFactory loggerFactory,
        IEnumerable<IAlieVenueAdapter>? providedAdapters = null)
    {
        ArgumentNullException.ThrowIfNull(configuration);
        ArgumentNullException.ThrowIfNull(loggerFactory);

        var logger = loggerFactory.CreateLogger<AlieSessionVenueAdapter>();
        _adapters = new Dictionary<string, IAlieVenueAdapter>(StringComparer.OrdinalIgnoreCase);

        foreach (var code in Dealers)
            _adapters[code] = new AlieSessionVenueAdapter(code, AlieVenueKind.Dealer, configuration, logger);

        foreach (var code in Platforms)
            _adapters[code] = new AlieSessionVenueAdapter(code, AlieVenueKind.Platform, configuration, logger);

        foreach (var adapter in providedAdapters ?? [])
        {
            if (string.IsNullOrWhiteSpace(adapter.VenueCode)) continue;

            // Kind is a credit property, not a transport one: letting an injected adapter change a
            // dealer into a platform would move where the PEP looks for the counterparty.
            if (_adapters.TryGetValue(adapter.VenueCode, out var existing) && existing.Kind != adapter.Kind)
                throw new InvalidOperationException(
                    $"Venue '{adapter.VenueCode}' is registered as {existing.Kind} but the supplied adapter declares {adapter.Kind}.");

            _adapters[adapter.VenueCode] = adapter;
        }
    }

    public IReadOnlyCollection<IAlieVenueAdapter> All => _adapters.Values;

    public IAlieVenueAdapter? Resolve(string venueCode) =>
        string.IsNullOrWhiteSpace(venueCode) ? null
        : _adapters.TryGetValue(venueCode, out var adapter) ? adapter
        : null;
}
