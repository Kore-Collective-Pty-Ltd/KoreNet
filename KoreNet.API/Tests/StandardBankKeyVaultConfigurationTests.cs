using KoreNet.API.Services.StandardBank;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class StandardBankKeyVaultConfigurationTests
{
    [Fact]
    public void TryCreate_WithoutDedicatedClientId_FailsClosed()
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection()
            .Build();

        var created = StandardBankKeyVaultCredentialFactory.TryCreate(
            configuration,
            out var credential,
            out var reason);

        Assert.False(created);
        Assert.Null(credential);
        Assert.Contains("ManagedIdentityClientId", reason, StringComparison.Ordinal);
    }
}