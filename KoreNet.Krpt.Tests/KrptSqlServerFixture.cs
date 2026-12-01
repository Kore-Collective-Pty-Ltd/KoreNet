using System.Data.Common;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Configuration;
using Microsoft.EntityFrameworkCore;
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
        // Bind directly to the container: UseKoreDb prefers KORENET_SQL_CONNECTION_STRING
        // (and siblings) over configuration, which would redirect schema setup.
        await using var context = new KrptTestDbContext(new DbContextOptionsBuilder<KrptTestDbContext>()
            .UseSqlServer(Container.GetConnectionString()).Options);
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
