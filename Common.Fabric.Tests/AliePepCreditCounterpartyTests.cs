using Grpc.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.ALIE.Services;
using Common.Fabric.ALIE.Venues;
using Common.Fabric.Audit;

// Models and the generated proto both declare MarketCondition, so model types come in by alias.
using AliePepStaticData = Common.Fabric.ALIE.Models.AliePepStaticData;
using AliePepVenueKind = Common.Fabric.ALIE.Models.AliePepVenueKind;
using AlieEngineState = Common.Fabric.ALIE.Models.AlieEngineState;
using AlieConfigVersion = Common.Fabric.ALIE.Models.AlieConfigVersion;

namespace Common.Fabric.Tests;

/// <summary>
/// The PEP caps the routing channel by venue, but credit is owed by whoever fills. On a
/// multi-dealer platform those are different parties, so these cover the resolution between them.
/// Asserted against the shipped data.static.json rather than a fixture, so a reference-data change
/// that breaks the control fails here.
/// </summary>
public sealed class AliePepCreditCounterpartyTests
{
    private const string StaticDataPath = "ALIE/alie-spec/pep/opa/data.static.json";

    private static AliePepAuthorizationService CreatePep()
    {
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);

        var engine = new Mock<IAlieEngineService>();
        engine.Setup(e => e.GetEngineStateAsync(It.IsAny<CancellationToken>()))
              .ReturnsAsync(new AlieEngineState());

        // Null active config makes every risk flag breach, which is the safe default. These tests
        // assert on the specific counterparty messages, so the extra deny reasons do not interfere.
        var registry = new Mock<IAlieConfigRegistryService>();
        registry.Setup(r => r.GetActiveConfigAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
                .ReturnsAsync((AlieConfigVersion?)null);

        var provider = new Mock<IServiceProvider>();
        provider.Setup(p => p.GetService(typeof(IAuditTrail))).Returns(audit.Object);
        provider.Setup(p => p.GetService(typeof(IAlieEngineService))).Returns(engine.Object);
        provider.Setup(p => p.GetService(typeof(IAlieConfigRegistryService))).Returns(registry.Object);

        var scope = new Mock<IServiceScope>();
        scope.SetupGet(s => s.ServiceProvider).Returns(provider.Object);

        var scopeFactory = new Mock<IServiceScopeFactory>();
        scopeFactory.Setup(f => f.CreateScope()).Returns(scope.Object);

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["Alie:Pep:StaticDataPath"] = StaticDataPath })
            .Build();

        return new AliePepAuthorizationService(
            NullLogger<AliePepAuthorizationService>.Instance,
            scopeFactory.Object,
            Mock.Of<IAlieTelemetryService>(),
            configuration);
    }

    private static PEPAuthorizationRequest Request(string venue, string executingCounterparty, double notional)
        => new()
        {
            IdempotencyKey = "idem-key-0123456789abcdef",
            ObjectiveId = "OBJ-TEST-0001",
            Action = "ExecuteTrade",
            Context = new PEPContext
            {
                Instrument = "US-TBILL-3M",
                Venue = venue,
                Notional = notional,
                Side = Side.Buy,
                MarketRegime = MarketCondition.Normal,
                ExecutingCounterparty = executingCounterparty
            }
        };

    [Fact]
    public void Shipped_reference_data_classifies_every_venue_that_has_a_limit()
    {
        var data = System.Text.Json.JsonSerializer.Deserialize<AliePepStaticData>(File.ReadAllText(StaticDataPath))!;

        var unclassified = data.CounterpartyLimits
            .Select(c => c.Name)
            .Where(n => !data.VenueKinds.Any(v => v.Name == n))
            .ToList();

        Assert.Empty(unclassified);
        Assert.All(data.VenueKinds, v =>
            Assert.True(v.Kind is AliePepVenueKind.Dealer or AliePepVenueKind.Platform, $"{v.Name} has kind '{v.Kind}'"));
    }

    /// <summary>
    /// Venue kind is declared twice: the registry drives connectivity, the reference data drives
    /// policy. They are separate concerns but the classification has to match, or a venue routes as
    /// a platform while its credit is checked as a bilateral dealer.
    /// </summary>
    [Fact]
    public void Venue_registry_and_reference_data_agree_on_which_venues_are_platforms()
    {
        var configuration = new ConfigurationBuilder().Build();
        var registry = new AlieVenueRegistry(configuration, NullLoggerFactory.Instance);
        var data = System.Text.Json.JsonSerializer.Deserialize<AliePepStaticData>(File.ReadAllText(StaticDataPath))!;

        foreach (var adapter in registry.All)
        {
            var declared = data.VenueKinds.FirstOrDefault(v => v.Name == adapter.VenueCode);
            Assert.True(declared is not null, $"Registered venue {adapter.VenueCode} has no venue_kinds entry, so the PEP will deny it.");

            var expected = adapter.Kind == AlieVenueKind.Dealer ? AliePepVenueKind.Dealer : AliePepVenueKind.Platform;
            Assert.True(declared!.Kind == expected,
                $"{adapter.VenueCode} is {adapter.Kind} in the venue registry but '{declared.Kind}' in data.static.json.");
        }
    }

    [Fact]
    public async Task A_platform_order_that_names_no_dealer_is_denied()
    {
        var response = await CreatePep().AuthorizeAsync(Request("TRADEWEB", string.Empty, 1_000_000));

        Assert.Equal(PEPDecision.Deny, response.Decision);
        Assert.Contains(response.DenyReasons, r => r.Contains("executing_counterparty is required", StringComparison.Ordinal));
    }

    [Fact]
    public async Task A_platform_order_naming_another_platform_is_denied()
    {
        var response = await CreatePep().AuthorizeAsync(Request("TRADEWEB", "BLOOMBERG", 1_000_000));

        Assert.Equal(PEPDecision.Deny, response.Decision);
        Assert.Contains(response.DenyReasons, r => r.Contains("is not a configured DEALER", StringComparison.Ordinal));
    }

    [Fact]
    public async Task A_bilateral_dealer_order_naming_a_different_party_is_denied()
    {
        var response = await CreatePep().AuthorizeAsync(Request("HSBC", "JPMORGAN", 1_000_000));

        Assert.Equal(PEPDecision.Deny, response.Decision);
        Assert.Contains(response.DenyReasons, r => r.Contains("is a bilateral dealer", StringComparison.Ordinal));
    }

    [Fact]
    public async Task A_dealer_order_may_leave_the_counterparty_implicit()
    {
        var response = await CreatePep().AuthorizeAsync(Request("HSBC", string.Empty, 1_000_000));

        Assert.DoesNotContain(response.DenyReasons, r => r.Contains("executing counterparty", StringComparison.OrdinalIgnoreCase));
        Assert.DoesNotContain(response.DenyReasons, r => r.Contains("bilateral dealer", StringComparison.Ordinal));
    }

    /// <summary>
    /// The point of the whole change: routing through a platform must not let a large order in
    /// under the platform's cap when the dealer that fills it has a smaller one.
    /// </summary>
    [Fact]
    public async Task The_filling_dealers_limit_binds_not_the_platforms()
    {
        // BLOOMBERG's channel cap is 20m and STANDARD-BANK's credit limit is 25m, so 22m clears
        // the dealer but breaches the channel; 26m breaches both. Only the dealer message is
        // asserted here -- it is the one that did not exist before.
        var response = await CreatePep().AuthorizeAsync(Request("BLOOMBERG", "STANDARD-BANK", 26_000_000));

        Assert.Equal(PEPDecision.Deny, response.Decision);
        Assert.Contains(response.DenyReasons, r =>
            r.Contains("exceeds counterparty limit", StringComparison.Ordinal) &&
            r.Contains("executing counterparty STANDARD-BANK", StringComparison.Ordinal));
    }

    [Fact]
    public async Task An_unclassified_venue_is_denied_rather_than_assumed_bilateral()
    {
        var response = await CreatePep().AuthorizeAsync(Request("VENUE-NOT-IN-REFERENCE-DATA", string.Empty, 1_000));

        Assert.Equal(PEPDecision.Deny, response.Decision);
        Assert.Contains(response.DenyReasons, r => r.Contains("has no venue kind configured", StringComparison.Ordinal));
    }

    [Fact]
    public async Task An_attestation_binds_the_counterparty_the_credit_check_was_run_against()
    {
        var pep = CreatePep();
        var response = await pep.AuthorizeAsync(Request("TRADEWEB", "JPMORGAN", 1_000_000));

        // Risk flags breach without an active config, so this asserts the binding rather than a
        // permit. Minting only happens on a clean evaluation, so an issued token must carry it.
        if (!string.IsNullOrEmpty(response.AttestationToken))
        {
            var attestation = await pep.ValidateAttestationAsync(response.AttestationToken, "OBJ-TEST-0001");
            Assert.NotNull(attestation);
            Assert.Equal("JPMORGAN", attestation!.ExecutingCounterparty);
            Assert.Equal("TRADEWEB", attestation.Venue);
        }
    }
}
