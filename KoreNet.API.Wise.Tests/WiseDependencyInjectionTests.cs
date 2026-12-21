using KoreNet.API.Services.Wise;

namespace KoreNet.API.Wise.Tests;

/// <summary>
/// KoreNet.API registers the verifier by type (Program.cs); the container must
/// be able to pick a constructor or every webhook fails with a 500.
/// </summary>
public sealed class WiseDependencyInjectionTests
{
    [Fact]
    public void Verifier_RegisteredByType_ResolvesFromContainer()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection().Build();
        using var provider = new ServiceCollection()
            .AddSingleton<IConfiguration>(configuration)
            .AddSingleton<WiseWebhookSignatureVerifier>()
            .BuildServiceProvider(new ServiceProviderOptions { ValidateOnBuild = true });

        var verifier = provider.GetRequiredService<WiseWebhookSignatureVerifier>();

        Assert.False(verifier.IsConfigured);
    }
}
