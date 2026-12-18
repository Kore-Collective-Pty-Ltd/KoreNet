using Azure.Identity;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public class MicrosoftGraphCredentialFactoryTests
{
    [Fact]
    public void Create_WithFederatedTokenConfiguration_UsesWorkloadIdentity()
    {
        var configuration = Configuration();
        var environment = EnvironmentValues(new Dictionary<string, string?>
        {
            ["AZURE_TENANT_ID"] = "11111111-1111-1111-1111-111111111111",
            ["AZURE_CLIENT_ID"] = "22222222-2222-2222-2222-222222222222",
            ["AZURE_FEDERATED_TOKEN_FILE"] = "/var/run/secrets/azure/tokens/azure-identity-token",
        });

        var credential = MicrosoftGraphCredentialFactory.Create(configuration, environment);

        Assert.IsType<WorkloadIdentityCredential>(credential);
    }

    [Fact]
    public void Create_WithoutFederatedToken_UsesClientSecretCredential()
    {
        var configuration = Configuration(new Dictionary<string, string?>
        {
            ["MicrosoftGraph:TenantId"] = "11111111-1111-1111-1111-111111111111",
            ["MicrosoftGraph:ClientId"] = "22222222-2222-2222-2222-222222222222",
            ["MicrosoftGraph:ClientSecret"] = "test-only-client-secret",
        });

        var credential = MicrosoftGraphCredentialFactory.Create(
            configuration,
            EnvironmentValues(new Dictionary<string, string?>()));

        Assert.IsType<ClientSecretCredential>(credential);
    }

    [Fact]
    public void Create_WithoutFederatedTokenOrClientSecret_FailsClosed()
    {
        var configuration = Configuration(new Dictionary<string, string?>
        {
            ["MicrosoftGraph:TenantId"] = "11111111-1111-1111-1111-111111111111",
            ["MicrosoftGraph:ClientId"] = "22222222-2222-2222-2222-222222222222",
        });

        var error = Assert.Throws<InvalidOperationException>(() =>
            MicrosoftGraphCredentialFactory.Create(
                configuration,
                EnvironmentValues(new Dictionary<string, string?>())));

        Assert.Contains("client secret", error.Message, StringComparison.OrdinalIgnoreCase);
    }

    private static IConfiguration Configuration(Dictionary<string, string?>? values = null)
        => new ConfigurationBuilder()
            .AddInMemoryCollection(values ?? new Dictionary<string, string?>())
            .Build();

    private static Func<string, string?> EnvironmentValues(Dictionary<string, string?> values)
        => name => values.TryGetValue(name, out var value) ? value : null;
}