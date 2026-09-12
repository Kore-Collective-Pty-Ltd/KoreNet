using KoreOps.Module.Services;
using Microsoft.Extensions.Configuration;
using System.Security.Cryptography;
using Xunit;

namespace KoreOps.Module.Tests;

public class KoreOpsEncryptionTests
{
    private static IConfiguration Config(string? key) => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?> { ["Encryption:Key"] = key }).Build();

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("invalid")]
    [InlineData("c2hvcnQ=")]
    public void InvalidKeysCannotGenerateSilentReplacements(string? key)
    {
        Assert.Throws<InvalidOperationException>(() => KoreOpsEncryptionConfiguration.Validate(Config(key)));
    }

    [Fact]
    public void AcceptsOnlyAes256KeyLength()
    {
        KoreOpsEncryptionConfiguration.Validate(Config(Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))));
        Assert.Throws<InvalidOperationException>(() => KoreOpsEncryptionConfiguration.Validate(Config(Convert.ToBase64String(RandomNumberGenerator.GetBytes(16)))));
    }
}