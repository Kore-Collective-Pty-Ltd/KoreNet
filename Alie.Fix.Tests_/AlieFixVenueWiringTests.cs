using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;
using Common.Fabric.ALIE.Venues;

namespace Alie.Fix.Tests;

/// <summary>
/// The engine is only useful if the registry can hand it out. These cover the seam between a
/// configured session and the fail-closed placeholder it replaces.
/// </summary>
public sealed class AlieFixVenueWiringTests
{
    private static IConfiguration Config(Dictionary<string, string?> values) =>
        new ConfigurationBuilder().AddInMemoryCollection(values).Build();

    private static Dictionary<string, string?> CompleteVenue(string code, string kind = "Dealer") => new()
    {
        [$"Alie:Venues:{code}:Endpoint"] = "fix.example-dealer.com",
        [$"Alie:Venues:{code}:Port"] = "9823",
        [$"Alie:Venues:{code}:SenderCompId"] = "KORENET",
        [$"Alie:Venues:{code}:TargetCompId"] = code,
        [$"Alie:Venues:{code}:CredentialSecretName"] = "kv-fix-logon",
        [$"Alie:Venues:{code}:Kind"] = kind
    };

    private static IAlieVenueRegistry BuildRegistry(IConfiguration configuration)
    {
        var services = new ServiceCollection();
        services.AddSingleton(configuration);
        services.AddSingleton<ILoggerFactory>(NullLoggerFactory.Instance);
        services.AddSingleton(typeof(ILogger<>), typeof(NullLogger<>));
        services.AddAlieFixVenues(configuration, _ => "pw");
        services.AddSingleton<IAlieVenueRegistry, AlieVenueRegistry>();
        return services.BuildServiceProvider().GetRequiredService<IAlieVenueRegistry>();
    }

    [Fact]
    public void A_configured_venue_resolves_to_the_FIX_transport_not_the_placeholder()
    {
        var registry = BuildRegistry(Config(CompleteVenue("JPMORGAN")));

        var adapter = registry.Resolve("JPMORGAN");

        Assert.NotNull(adapter);
        Assert.IsType<FixVenueAdapter>(adapter);
        Assert.True(adapter!.IsConfigured);
    }

    [Fact]
    public void An_unconfigured_venue_keeps_the_fail_closed_placeholder()
    {
        var registry = BuildRegistry(Config(CompleteVenue("JPMORGAN")));

        var adapter = registry.Resolve("GOLDMAN");

        Assert.NotNull(adapter);
        Assert.IsNotType<FixVenueAdapter>(adapter);
        Assert.False(adapter!.IsConfigured);
    }

    /// <summary>
    /// Half a session is worse than none: it would register as a real transport and fail at the
    /// first order rather than at startup.
    /// </summary>
    [Fact]
    public void A_partially_configured_venue_is_not_registered_as_a_transport()
    {
        var partial = CompleteVenue("BARCLAYS");
        partial.Remove("Alie:Venues:BARCLAYS:CredentialSecretName");

        var registry = BuildRegistry(Config(partial));

        Assert.IsNotType<FixVenueAdapter>(registry.Resolve("BARCLAYS"));
    }

    [Fact]
    public void Describe_names_the_missing_fields_rather_than_just_reporting_not_ready()
    {
        var partial = CompleteVenue("HSBC");
        partial.Remove("Alie:Venues:HSBC:SenderCompId");
        partial.Remove("Alie:Venues:HSBC:Port");

        var described = AlieFixServiceCollectionExtensions.DescribeConfiguredVenues(Config(partial));

        Assert.Contains("SenderCompId", described["HSBC"], StringComparison.Ordinal);
        Assert.Contains("Port", described["HSBC"], StringComparison.Ordinal);
    }

    /// <summary>
    /// Venue kind decides where the PEP looks for the credit counterparty, so a transport must not
    /// be able to turn a bilateral dealer into a platform by configuration alone.
    /// </summary>
    [Fact]
    public void An_adapter_may_not_reclassify_a_venue_it_replaces()
    {
        var configuration = Config(CompleteVenue("JPMORGAN", kind: "Platform"));

        var ex = Assert.Throws<InvalidOperationException>(() => BuildRegistry(configuration));

        Assert.Contains("JPMORGAN", ex.Message, StringComparison.Ordinal);
        Assert.Contains("Dealer", ex.Message, StringComparison.Ordinal);
        Assert.Contains("Platform", ex.Message, StringComparison.Ordinal);
    }

    [Fact]
    public void With_no_venue_configuration_at_all_every_venue_stays_fail_closed()
    {
        var registry = BuildRegistry(Config([]));

        Assert.NotEmpty(registry.All);
        Assert.All(registry.All, a =>
        {
            Assert.IsNotType<FixVenueAdapter>(a);
            Assert.False(a.IsConfigured);
        });
    }
}
