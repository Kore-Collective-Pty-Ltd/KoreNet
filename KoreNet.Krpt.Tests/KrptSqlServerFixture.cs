using System.Data.Common;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Configuration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Testcontainers.MsSql;
using Xunit;
using KoreNet.Common.Persistence;

namespace KoreNet.Krpt.Tests;

[CollectionDefinition(Name)]
public sealed class KrptSqlServerCollection : ICollectionFixture<KrptSqlServerFixture>
{
    public const string Name = "KRPT isolated SQL Server";
}

public sealed class KrptSqlServerFixture : IAsyncLifetime
{
    public MsSqlContainer Container { get; } = new MsSqlBuilder()
        .WithImage("mcr.microsoft.com/mssql/server:2022-CU14-ubuntu-22.04")
        .WithPassword("KoreNet_Krpt_Isolated_9!").Build();

    public DbDataSource CreateDataSource() => KoreDb.CreateDataSource(Container.GetConnectionString());

    public async Task InitializeAsync()
    {
        await Container.StartAsync();
        // UseKoreDb ignores its legacy connection-string argument and resolves the SQL Server
        // connection from configuration first, then the environment. Supplying the container
        // as ConnectionStrings:FabricSqlDb keeps production resolution and guarantees an
        // ambient KORENET_SQL_CONNECTION_STRING can never redirect this fixture.
        var cfg = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ConnectionStrings:FabricSqlDb"] = Container.GetConnectionString(),
            })
            .Build();
        await using var context = new KrptTestDbContext(new DbContextOptionsBuilder<KrptTestDbContext>()
            .UseKoreDb(null, cfg).Options);
        await context.Database.EnsureCreatedAsync();
    }

    public Task DisposeAsync() => Container.DisposeAsync().AsTask();

    private sealed class KrptTestDbContext(DbContextOptions<KrptTestDbContext> options) : DbContext(options)
    {
        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            modelBuilder.HasDefaultSchema("payments_sa");
            modelBuilder.ApplyConfiguration(new IdempotencyRecordConfiguration());
            modelBuilder.ApplyConfiguration(new OutboxMessageConfiguration());
        }
    }
}
