using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Venues;

namespace Alie.Fix;

public static class AlieFixServiceCollectionExtensions
{
    private const string VenuesSection = "Alie:Venues";

    /// <summary>
    /// Registers a FIX transport for every venue with complete session configuration. A venue with
    /// partial or absent configuration is deliberately skipped, leaving the fail-closed placeholder
    /// in the registry — a half-configured session that appears registered is worse than none.
    /// </summary>
    /// <param name="credentialResolver">
    /// Resolves a Key Vault secret name to the logon password. The host owns this; the transport
    /// never reads a vault itself and never holds a credential in configuration.
    /// </param>
    public static IServiceCollection AddAlieFixVenues(
        this IServiceCollection services,
        IConfiguration configuration,
        Func<string, string?> credentialResolver)
    {
        ArgumentNullException.ThrowIfNull(services);
        ArgumentNullException.ThrowIfNull(configuration);
        ArgumentNullException.ThrowIfNull(credentialResolver);

        foreach (var venue in configuration.GetSection(VenuesSection).GetChildren())
        {
            var options = ReadOptions(venue);
            if (!options.IsComplete) continue;

            var kind = ParseKind(venue["Kind"]);
            services.AddSingleton<IAlieVenueAdapter>(sp => new FixVenueAdapter(
                options,
                kind,
                credentialResolver,
                sp.GetRequiredService<ILogger<FixVenueAdapter>>()));
        }

        return services;
    }

    /// <summary>Venues that are configured well enough to trade, and why the others are not.</summary>
    public static IReadOnlyDictionary<string, string> DescribeConfiguredVenues(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var venue in configuration.GetSection(VenuesSection).GetChildren())
        {
            var options = ReadOptions(venue);
            result[venue.Key] = options.IsComplete
                ? "configured"
                : $"not onboarded; missing {string.Join(", ", options.MissingFields())}";
        }
        return result;
    }

    private static FixSessionOptions ReadOptions(IConfigurationSection venue) => new()
    {
        VenueCode = venue.Key,
        Host = venue["Endpoint"] ?? venue["Host"] ?? string.Empty,
        Port = int.TryParse(venue["Port"], out var port) ? port : 0,
        SenderCompId = venue["SenderCompId"] ?? string.Empty,
        TargetCompId = venue["TargetCompId"] ?? string.Empty,
        CredentialSecretName = venue["CredentialSecretName"] ?? string.Empty,
        BeginString = venue["BeginString"] ?? "FIX.4.4",
        HeartBtInt = int.TryParse(venue["HeartBtInt"], out var hb) ? hb : 30,
        UseSsl = !bool.TryParse(venue["UseSsl"], out var ssl) || ssl,
        FileStorePath = venue["FileStorePath"] ?? string.Empty,
        FileLogPath = venue["FileLogPath"] ?? string.Empty
    };

    private static AlieVenueKind ParseKind(string? kind) =>
        string.Equals(kind, "Platform", StringComparison.OrdinalIgnoreCase)
            ? AlieVenueKind.Platform
            : AlieVenueKind.Dealer;
}
