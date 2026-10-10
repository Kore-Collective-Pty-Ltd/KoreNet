using KoreOps.Module.Services;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Npgsql;
using Xunit;

namespace KoreOps.Module.Tests;

public class KoreOpsPostgresTests : IDisposable
{
    private static readonly string[] EnvironmentKeys =
    [
        "KORENET_DB_PROVIDER", "KORE_DB_PROVIDER", "FABRIC_DB_PROVIDER", "DB_PROVIDER",
        "KORENET_SQL_CONNECTION_STRING", "AZURE_SQL_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING", "SQLSERVER_CONNECTION_STRING"
    ];

    private readonly Dictionary<string, string?> _savedEnvironment =
        EnvironmentKeys.ToDictionary(key => key, Environment.GetEnvironmentVariable);

    public KoreOpsPostgresTests()
    {
        foreach (var key in EnvironmentKeys)
            Environment.SetEnvironmentVariable(key, null);
    }

    public void Dispose()
    {
        foreach (var (key, value) in _savedEnvironment)
            Environment.SetEnvironmentVariable(key, value);
    }

    private static IConfiguration SqlConfig(string? sql, string provider = "sqlserver") =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = provider,
            ["ConnectionStrings:FabricSqlDb"] = sql
        }).Build();

    private static IConfiguration Config(string? primary, string? fallback = null) =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "postgres",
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

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("Host=example.postgres.database.azure.com;Database=operations")]
    [InlineData("Server=localhost;Initial Catalog=operations")]
    [InlineData("Server=example.database.windows.net.attacker.test;Initial Catalog=operations")]
    [InlineData("Server=example.database.windows.net,1433;Initial Catalog=operations")]
    [InlineData("Server=example.database.windows.net")]
    public void RejectsMissingOrNonAzureSql(string? raw)
    {
        Assert.Throws<InvalidOperationException>(() => KoreOpsPostgres.Resolve(SqlConfig(raw)));
    }

    [Fact]
    public void EnforcesEncryptionAndBoundedCommandsForAzureSql()
    {
        var result = new SqlConnectionStringBuilder(KoreOpsPostgres.Resolve(SqlConfig(
            "Server=example.database.windows.net;Initial Catalog=operations;Encrypt=false;TrustServerCertificate=true;Connect Timeout=0;Command Timeout=0")));
        Assert.Equal(SqlConnectionEncryptOption.Mandatory, result.Encrypt);
        Assert.False(result.TrustServerCertificate);
        Assert.Equal(5, result.ConnectTimeout);
        Assert.Equal(5, result.CommandTimeout);
        Assert.Equal("operations", result.InitialCatalog);
    }

    [Theory]
    [InlineData("mssql")]
    [InlineData("azuresql")]
    public void SqlProviderAliasesResolveToTheAzureSqlArm(string provider)
    {
        var result = new SqlConnectionStringBuilder(KoreOpsPostgres.Resolve(SqlConfig(
            "Server=example.database.windows.net;Initial Catalog=operations", provider)));
        Assert.Equal("operations", result.InitialCatalog);
    }

    [Fact]
    public void PostgresConnectionStringIsNotAFallbackForTheSqlServerArm()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "sqlserver",
            ["KORENET_PG_CONNECTION_STRING"] = "Host=example.postgres.database.azure.com;Database=operations"
        }).Build();
        Assert.Throws<InvalidOperationException>(() => KoreOpsPostgres.Resolve(configuration));
    }
}