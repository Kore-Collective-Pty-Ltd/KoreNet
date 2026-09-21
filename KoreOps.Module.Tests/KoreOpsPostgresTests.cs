using KoreOps.Module.Services;
using Microsoft.Extensions.Configuration;
using Npgsql;
using Xunit;

namespace KoreOps.Module.Tests;

public class KoreOpsPostgresTests
{
    private static IConfiguration Config(string? primary, string? fallback = null) =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KORENET_PG_CONNECTION_STRING"] = primary,
            ["POSTGRES_CONNECTION_STRING"] = fallback
        }).Build();

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("Server=sql.database.windows.net;Initial Catalog=operations;Integrated Security=true")]
    [InlineData("Host=localhost;Database=operations")]
    [InlineData("Host=postgres.svc.cluster.local;Database=operations")]
    [InlineData("Host=localhost;Database=operations;Application Name=example.postgres.database.azure.com")]
    [InlineData("Host=example.postgres.database.azure.com.attacker.test;Database=operations")]
    [InlineData("Host=localhost,example.postgres.database.azure.com;Database=operations")]
    [InlineData("Host=example.postgres.database.azure.com")]
    public void RejectsMissingOrNonAzurePostgres(string? raw)
    {
        Assert.Throws<InvalidOperationException>(() => KoreOpsPostgres.Resolve(Config(raw)));
    }

    [Fact]
    public void EnforcesTlsReadOnlyAndBoundedCommands()
    {
        var result = new NpgsqlConnectionStringBuilder(KoreOpsPostgres.Resolve(Config(
            "Host=example.postgres.database.azure.com;Database=operations;SSL Mode=Disable;Timeout=0;Command Timeout=0")));
        Assert.Equal(SslMode.VerifyFull, result.SslMode);
        Assert.Equal(5, result.Timeout);
        Assert.Equal(5, result.CommandTimeout);
        Assert.Equal("-c default_transaction_read_only=on", result.Options);
        Assert.False(result.IncludeErrorDetail);
    }

    [Fact]
    public void AcceptsPostgresFallbackOnlyWhenPrimaryIsEmpty()
    {
        const string fallback = "Host=example.postgres.database.azure.com;Database=operations";
        Assert.Equal("operations", new NpgsqlConnectionStringBuilder(KoreOpsPostgres.Resolve(Config(" ", fallback))).Database);
        Assert.Throws<InvalidOperationException>(() => KoreOpsPostgres.Resolve(Config("Host=localhost;Database=operations", fallback)));
    }
}