using KoreNet.Common.Persistence;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

[Collection("Provider environment")]
public sealed class KoreDbProviderTests : IDisposable
{
    private static readonly string[] EnvironmentKeys =
    [
        "KORENET_DB_PROVIDER", "KORE_DB_PROVIDER", "FABRIC_DB_PROVIDER", "DB_PROVIDER",
        "KORENET_SQL_CONNECTION_STRING", "AZURE_SQL_CONNECTION_STRING",
        "FABRIC_SQL_CONNECTION_STRING", "SQLSERVER_CONNECTION_STRING",
        "KORENET_PG_CONNECTION_STRING", "FABRIC_DB_CONNECTION_STRING",
        "AZURE_POSTGRESQL_CONNECTION_STRING", "KORENET_SQL_MAX_POOL_SIZE",
        "ConnectionStrings__FabricDb", "ConnectionStrings__FabricSqlDb"
    ];

    private const string SqlConnection = "Server=localhost;Database=ModelOnly;Integrated Security=true;Encrypt=true";
    private readonly Dictionary<string, string?> savedEnvironment =
        EnvironmentKeys.ToDictionary(key => key, Environment.GetEnvironmentVariable);

    public KoreDbProviderTests()
    {
        foreach (var key in EnvironmentKeys)
            Environment.SetEnvironmentVariable(key, null);
    }

    public void Dispose()
    {
        foreach (var (key, value) in savedEnvironment)
            Environment.SetEnvironmentVariable(key, value);
    }

    [Fact]
    public void UnconfiguredEntryPointsConsistentlyUseSqlServer()
    {
        Assert.Equal(KoreDb.SqlServer, KoreDb.Provider());
        Assert.True(KoreDb.IsSqlServer(null));
        using var connection = KoreDb.Create(SqlConnection);
        Assert.IsType<SqlConnection>(connection);
        using var source = KoreDb.CreateDataSource(SqlConnection);
        using var sourceConnection = source.CreateConnection();
        Assert.IsType<SqlConnection>(sourceConnection);
        Assert.Equal("SYSUTCDATETIME()", KoreDb.NowFn());
        using var context = new DbContext(new DbContextOptionsBuilder().UseProvider(SqlConnection).Options);
        Assert.True(context.Database.IsSqlServer());
        using var genericContext = new DbContext(
            new DbContextOptionsBuilder<DbContext>().UseProvider(SqlConnection).Options);
        Assert.True(genericContext.Database.IsSqlServer());
    }

    [Theory]
    [InlineData("sqlserver")]
    [InlineData("mssql")]
    [InlineData("AZURESQL")]
    public void SqlAliasesAreNormalized(string provider)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["KoreDb:Provider"] = provider }).Build();
        Assert.Equal(KoreDb.SqlServer, KoreDb.Provider(configuration));
        Assert.True(KoreDb.IsSqlServer(provider));
    }

    [Theory]
    [InlineData("")]
    [InlineData(" ")]
    [InlineData("sqlsever")]
    public void InvalidProviderCannotSilentlySelectPostgres(string provider)
    {
        Environment.SetEnvironmentVariable("KORENET_DB_PROVIDER", provider);
        // Windows removes empty environment variables; test empty config explicitly.
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["KoreDb:Provider"] = provider }).Build();
        Assert.Throws<InvalidOperationException>(() => KoreDb.Provider(configuration));
        Assert.Throws<InvalidOperationException>(() => KoreDb.Create(SqlConnection, provider));
        Assert.Throws<InvalidOperationException>(() => KoreDb.NowFn(provider));
        Assert.Throws<InvalidOperationException>(() => KoreDb.CreateDataSource(SqlConnection, provider));
        Assert.Throws<InvalidOperationException>(() => new DbContextOptionsBuilder().UseProvider(SqlConnection, provider));
    }

    [Fact]
    public void SqlDefaultNeverResolvesLegacyConnectionAsFallback()
    {
        Environment.SetEnvironmentVariable("KORENET_PG_CONNECTION_STRING", "Host=legacy;Database=legacy");
        Assert.Null(KoreDb.ResolveConnectionString(null, null));
        Assert.Throws<InvalidOperationException>(() =>
            new DbContextOptionsBuilder().UseKoreDb("Host=legacy;Database=legacy"));
        Assert.Throws<InvalidOperationException>(() =>
            KoreDb.CreateResolved("Host=legacy;Database=legacy"));
    }

    [Fact]
    public void PoolCapAppendedToSqlServerStrings()
    {
        var capped = KoreDb.ApplySqlPoolCap("Server=db;Database=KoreNetProd;User Id=u;Password=p;");
        Assert.EndsWith("Max Pool Size=50", capped);
        var parsed = new SqlConnectionStringBuilder(capped);
        Assert.Equal(50, parsed.MaxPoolSize);
    }

    [Fact]
    public void PoolCapHonoursOverrideAndDisable()
    {
        Environment.SetEnvironmentVariable("KORENET_SQL_MAX_POOL_SIZE", "25");
        Assert.EndsWith("Max Pool Size=25",
            KoreDb.ApplySqlPoolCap("Server=db;Database=d"));
        Environment.SetEnvironmentVariable("KORENET_SQL_MAX_POOL_SIZE", "0");
        Assert.Equal("Server=db;Database=d",
            KoreDb.ApplySqlPoolCap("Server=db;Database=d"));
    }

    [Theory]
    [InlineData("Server=db;Database=d;Max Pool Size=200")]
    [InlineData("Server=db;Database=d;Pooling=false")]
    [InlineData("Driver={ODBC Driver 18};Server=db;Database=d")]
    [InlineData("Host=pg;Database=d;Username=u")]
    public void PoolCapLeavesDeclaredOrForeignStringsUnchanged(string connectionString)
    {
        Assert.Equal(connectionString, KoreDb.ApplySqlPoolCap(connectionString));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("Host=legacy;Database=legacy;Username=legacy")]
    [InlineData("Server=localhost;Database=WrongDatabase;Integrated Security=true")]
    public void FabricRegistrationUsesDedicatedSqlServerConnection(string? legacyConnection)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?>
            {
                ["ConnectionStrings:FabricSqlDb"] = SqlConnection,
                ["ConnectionStrings:FabricDb"] = legacyConnection
            }).Build();
        var services = new ServiceCollection();
        Fabric.Data.DependencyInjection.AddFabricData(services, configuration);
        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();
        var options = scope.ServiceProvider.GetRequiredService<DbContextOptions<Fabric.Data.Data.FabricDbContext>>();
        var extension = Microsoft.EntityFrameworkCore.Infrastructure.RelationalOptionsExtension.Extract(options);
        Assert.Equal("ModelOnly", new SqlConnectionStringBuilder(extension.ConnectionString).InitialCatalog);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("Host=legacy;Database=legacy;Username=legacy")]
    public void FabricRegistrationFailsClosedWithoutSqlServerConnection(string? connection)
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["ConnectionStrings:FabricDb"] = connection }).Build();
        var services = new ServiceCollection();
        Fabric.Data.DependencyInjection.AddFabricData(services, configuration);
        using var provider = services.BuildServiceProvider();
        using var scope = provider.CreateScope();
        Assert.Throws<InvalidOperationException>(() =>
            scope.ServiceProvider.GetRequiredService<DbContextOptions<Fabric.Data.Data.FabricDbContext>>());
    }

    [Fact]
    public void DefaultEfBindingUsesConfiguredSqlConnection()
    {
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["ConnectionStrings:FabricSqlDb"] = SqlConnection }).Build();
        using var context = new DbContext(new DbContextOptionsBuilder()
            .UseKoreDb("Host=legacy;Database=legacy", configuration).Options);
        Assert.True(context.Database.IsSqlServer());
        var resolved = new SqlConnectionStringBuilder(context.Database.GetConnectionString());
        Assert.Equal("localhost", resolved.DataSource);
        Assert.Equal("ModelOnly", resolved.InitialCatalog);
        Assert.True(resolved.IntegratedSecurity);
        Assert.Equal(SqlConnectionEncryptOption.Mandatory, resolved.Encrypt);
    }

    [Theory]
    [InlineData("postgres")]
    [InlineData("postgresql")]
    [InlineData("npgsql")]
    public void LegacyProviderCannotCreateApplicationPersistence(string provider)
    {
        Environment.SetEnvironmentVariable("KORENET_DB_PROVIDER", provider);
        Assert.Throws<InvalidOperationException>(() => KoreDb.Provider());
        Assert.Throws<InvalidOperationException>(() => KoreDb.Create(SqlConnection, provider));
        Assert.Throws<InvalidOperationException>(() => KoreDb.CreateDataSource(SqlConnection, provider));
        Assert.Throws<InvalidOperationException>(() => KoreDb.NowFn(provider));
        Assert.Throws<InvalidOperationException>(() => new DbContextOptionsBuilder().UseProvider(SqlConnection, provider));
        Assert.Throws<InvalidOperationException>(() => new DbContextOptionsBuilder().UseKoreDb("Host=legacy;Database=legacy"));
    }
}

[CollectionDefinition("Provider environment", DisableParallelization = true)]
public sealed class ProviderEnvironmentCollection;
