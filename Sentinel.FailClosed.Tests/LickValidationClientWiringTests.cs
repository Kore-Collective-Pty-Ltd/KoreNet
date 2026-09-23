using System.Net.Http;
using System.Reflection;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.Core.Extensions;
using Sentinel.Core.Services;
using Xunit;

namespace Sentinel.FailClosed.Tests;

// The multisig approval gate is only real if LICK is actually reachable. A typed client whose
// BaseAddress never reaches the resolved instance turns every verification into a swallowed
// exception, which reads as "approval rejected" forever.
public class LickValidationClientWiringTests
{
    private static ServiceProvider BuildProviderLikeTheApi()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Sentinel:LICKVerifyUrl"] = "https://lick.example.test/verify",
            })
            .Build();

        var services = new ServiceCollection();
        services.AddLogging();
        services.AddHttpClient();
        services.AddSentinelCore(configuration);
        return services.BuildServiceProvider();
    }

    private static HttpClient InjectedClient(object service)
    {
        var field = service.GetType().GetField("_httpClient", BindingFlags.NonPublic | BindingFlags.Instance);
        Assert.NotNull(field);
        var client = field!.GetValue(service) as HttpClient;
        Assert.NotNull(client);
        return client!;
    }

    [Fact]
    public void ResolvedThroughInterface_HasTheConfiguredLickBaseAddress()
    {
        using var provider = BuildProviderLikeTheApi();
        using var scope = provider.CreateScope();

        var service = scope.ServiceProvider.GetRequiredService<ILICKValidationService>();

        var baseAddress = InjectedClient(service).BaseAddress;
        Assert.True(baseAddress is not null,
            "ILICKValidationService resolved with an HttpClient that has no BaseAddress, so the " +
            "relative POST to /api/lick/validate throws and every approval is silently rejected.");
        Assert.Equal("lick.example.test", baseAddress!.Host);
    }

    [Fact]
    public void ResolvedAsConcreteType_HasTheConfiguredLickBaseAddress()
    {
        using var provider = BuildProviderLikeTheApi();
        using var scope = provider.CreateScope();

        var service = scope.ServiceProvider.GetRequiredService<LICKValidationService>();

        var baseAddress = InjectedClient(service).BaseAddress;
        Assert.True(baseAddress is not null,
            "LICKValidationService resolved with an HttpClient that has no BaseAddress.");
        Assert.Equal("lick.example.test", baseAddress!.Host);
    }
}
