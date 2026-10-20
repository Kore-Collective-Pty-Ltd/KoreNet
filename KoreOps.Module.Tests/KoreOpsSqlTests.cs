using KoreOps.Module.Services;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreOps.Module.Tests;

public class KoreOpsSqlTests : IDisposable
{
    private static readonly string[] EnvironmentKeys =
    [
        "KORENET_DB_PROVIDER", "KORE_DB_PROVIDER", "FABRIC_DB_PROVIDER", "DB_PROVIDER",
        "KORENET_SQL_CONNECTION_STRING", "AZURE_SQL_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING", "SQLSERVER_CONNECTION_STRING"
    ];

    private readonly Dictionary<string, string?> _savedEnvironment =
        EnvironmentKeys.ToDictionary(key => key, Environment.GetEnvironmentVariable);

    public KoreOpsSqlTests()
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
        Assert.Throws<InvalidOperationException>(() => KoreOpsDb.Resolve(SqlConfig(raw)));
    }

    [Fact]
    public void EnforcesEncryptionAndBoundedCommandsForAzureSql()
    {
        var result = new SqlConnectionStringBuilder(KoreOpsDb.Resolve(SqlConfig(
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
        var result = new SqlConnectionStringBuilder(KoreOpsDb.Resolve(SqlConfig(
            "Server=example.database.windows.net;Initial Catalog=operations", provider)));
        Assert.Equal("operations", result.InitialCatalog);
    }

    [Fact]
    public void PostgresProviderSelectionIsRejected()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "postgres",
            ["ConnectionStrings:FabricSqlDb"] = "Server=example.database.windows.net;Initial Catalog=operations"
        }).Build();
        Assert.Throws<InvalidOperationException>(() => KoreOpsDb.Resolve(configuration));
    }
}
