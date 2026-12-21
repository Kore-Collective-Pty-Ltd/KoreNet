using Common.Fabric.Audit;
using Common.Fabric.Security;
using FluentAssertions;
using MessagingRail.Adapters.Module;
using MessagingRail.Adapters.Module.Abstractions;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Moq;
using Xunit;

namespace KORS.GoLive.Module.Tests;

/// <summary>
/// Rail adapter constructors throw when their gateway URL is absent, and one
/// unconfigured adapter breaks resolution of the whole enumerable. These tests pin
/// the configuration gate that keeps an unwired rail out of the container.
/// </summary>
public class MessagingRailAdapterRegistrationTests
{
    private const string PasaGatewayKey = "MessagingRails:PASA:GatewayUrl";
    private const string AchGatewayKey = "MessagingRails:ACH:GatewayUrl";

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
        services.AddMessagingRailAdapters(configuration);
        return services.BuildServiceProvider();
    }

    [Fact]
    public void NoConfiguredRails_ResolvesEmptyRatherThanThrowing()
    {
        using var provider = BuildProvider(ConfigurationWith());

        provider.GetServices<IMessagingRailAdapter>().Should().BeEmpty();
    }

    [Fact]
    public void ConfiguredRail_IsResolvable()
    {
        using var provider = BuildProvider(ConfigurationWith((PasaGatewayKey, "https://pasa.example.invalid")));

        var adapters = provider.GetServices<IMessagingRailAdapter>().ToList();

        adapters.Should().ContainSingle();
        adapters[0].AdapterId.Should().Be("PASA_SETTLEMENT");
    }

    [Fact]
    public void OnlyConfiguredRailsAreRegistered()
    {
        var configuration = ConfigurationWith(
            (PasaGatewayKey, "https://pasa.example.invalid"),
            (AchGatewayKey, "https://ach.example.invalid"));

        using var provider = BuildProvider(configuration);

        provider.GetServices<IMessagingRailAdapter>()
            .Select(a => a.AdapterId)
            .Should().BeEquivalentTo(new[] { "PASA_SETTLEMENT", "ACH_CLEARING" });
    }

    [Fact]
    public void AllTenRailsAreEligibleForRegistration()
    {
        var everyRail = new[]
        {
            "ACH", "CHAPS", "CardSettlement", "FIX", "Fedwire",
            "FpML", "PASA", "PayShap", "RTGS", "SEPA",
        }.Select(name => ($"MessagingRails:{name}:GatewayUrl", $"https://{name}.example.invalid")).ToArray();

        using var provider = BuildProvider(ConfigurationWith(everyRail));

        provider.GetServices<IMessagingRailAdapter>().Should().HaveCount(10);
    }

    [Fact]
    public void GetConfiguredRailSettings_ReportsOnlyConfiguredKeys()
    {
        var configuration = ConfigurationWith((PasaGatewayKey, "https://pasa.example.invalid"));

        MessagingRail.Adapters.Module.DependencyInjection.GetConfiguredRailSettings(configuration)
            .Should().BeEquivalentTo(new[] { PasaGatewayKey });
    }
}
