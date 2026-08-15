using Common.Fabric.Audit;
using Common.Fabric.Security;
using CoreBanking.Connectors.Module;
using CoreBanking.Connectors.Module.Abstractions;
using FluentAssertions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// Every connector constructor throws when its gateway URL is absent, so registration
/// is gated on configuration. These tests pin that gate: an unconfigured connector must
/// stay out of the container rather than break resolution for the configured ones.
/// </summary>
public class CoreBankingConnectorRegistrationTests
{
    private const string AvaloqGatewayKey = "CoreBanking:Avaloq:GatewayUrl";
    private const string TcsBancsGatewayKey = "CoreBanking:TCSBaNCS:GatewayUrl";

    private static IConfiguration ConfigurationWith(params (string Key, string Value)[] settings)
        => new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value)))
            .Build();

    private static ServiceProvider BuildProvider(IConfiguration configuration)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton(configuration);
        services.AddSingleton(Mock.Of<IAuditTrail>());
        services.AddSingleton(Mock.Of<ILickSigner>());
        services.AddCoreBankingConnectors(configuration);
        return services.BuildServiceProvider();
    }

    [Fact]
    public void NoConfiguredGateways_ResolvesEmptyRatherThanThrowing()
    {
        using var provider = BuildProvider(ConfigurationWith());

        var connectors = provider.GetServices<ICoreBankingConnector>();

        connectors.Should().BeEmpty();
    }

    [Fact]
    public void ConfiguredGateway_MakesThatConnectorResolvable()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Should().ContainSingle();
        connectors[0].ConnectorId.Should().Be("AVALOQ_CBS");
    }

    [Fact]
    public void PreviouslyUnwiredConnectorsBecomeReachableWhenConfigured()
    {
        // TCS BaNCS ships a full implementation but was never registered, so the
        // registry reported a healthy estate while silently omitting it.
        var configuration = ConfigurationWith((TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var connectors = provider.GetServices<ICoreBankingConnector>().ToList();

        connectors.Select(c => c.ConnectorId).Should().Contain("TCS_BANCS");
    }

    [Fact]
    public void OnlyConfiguredConnectorsAreRegistered()
    {
        var configuration = ConfigurationWith(
            (AvaloqGatewayKey, "https://avaloq.example.invalid"),
            (TcsBancsGatewayKey, "https://bancs.example.invalid"));

        using var provider = BuildProvider(configuration);
        var ids = provider.GetServices<ICoreBankingConnector>().Select(c => c.ConnectorId).ToList();

        ids.Should().BeEquivalentTo(new[] { "AVALOQ_CBS", "TCS_BANCS" });
    }

    [Fact]
    public void GetConfiguredConnectorSettings_ReportsOnlyConfiguredKeys()
    {
        var configuration = ConfigurationWith((AvaloqGatewayKey, "https://avaloq.example.invalid"));

        var configured = CoreBanking.Connectors.Module.DependencyInjection
            .GetConfiguredConnectorSettings(configuration);

        configured.Should().BeEquivalentTo(new[] { AvaloqGatewayKey });
    }

    [Fact]
    public void AllSixteenConnectorsAreEligibleForRegistration()
    {
        var everyGateway = new[]
        {
            "Avaloq", "Backbase", "Bantotal", "FIS", "Finacle", "Finastra", "Fiserv", "Flexcube",
            "Hogan", "Mambu", "Nucleus", "OFSS", "SAPBanking", "Silverlake", "TCSBaNCS", "Temenos",
        }.Select(name => ($"CoreBanking:{name}:GatewayUrl", $"https://{name}.example.invalid")).ToArray();

        using var provider = BuildProvider(ConfigurationWith(everyGateway));

        provider.GetServices<ICoreBankingConnector>().Should().HaveCount(16);
    }
}
