using KoreNet.API.Data;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

[Collection("Provider environment")]
public sealed class ApiConnectionSourceTests
{
    private const string Connection = "Server=localhost;Database=ModelOnly;Integrated Security=true;Encrypt=true";

    [Fact]
    public void LegacyClassNameUsesOnlySqlServerConnections()
    {
        var source = new NpgsqlConnectionSource(Connection);
        Assert.True(source.IsSqlServer);
        using var connection = source.CreateConnection();
        Assert.IsType<SqlConnection>(connection);
        using var overridden = source.CreateConnection("Server=localhost;Database=OtherModel;Integrated Security=true");
        Assert.IsType<SqlConnection>(overridden);
        Assert.Equal("OtherModel", overridden.Database);
    }

    [Fact]
    public void LegacyConnectionStringsAreNotSilentlyAccepted()
    {
        Assert.Throws<ArgumentException>(() => new NpgsqlConnectionSource("Host=legacy;Database=legacy"));
        Assert.Throws<ArgumentException>(() => new SqlConnectionSource(""));
        var source = new SqlConnectionSource(Connection);
        Assert.Throws<ArgumentException>(() => source.CreateConnection("Host=legacy;Database=legacy"));
    }

    [Theory]
    [InlineData("sqlserver")]
    [InlineData("mssql")]
    [InlineData("azuresql")]
    public void ConfigurationResolutionIgnoresLegacyFallback(string provider)
    {
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = provider,
            ["ConnectionStrings:FabricSqlDb"] = Connection
        }).Build();
        var source = KoreDbConnectionSource.Resolve(config, pgConnectionString: "Host=legacy;Database=legacy");
        Assert.True(source.IsSqlServer);
        using var connection = source.CreateConnection();
        Assert.IsType<SqlConnection>(connection);
    }
}