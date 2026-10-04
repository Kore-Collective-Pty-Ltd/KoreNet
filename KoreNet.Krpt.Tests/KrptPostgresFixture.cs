using KoreNet.Persistence.Postgres.Abstractions;
using KoreNet.Persistence.Postgres.Configuration;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using Testcontainers.PostgreSql;
using Xunit;
using KoreNet.Common.Persistence;

namespace KoreNet.Krpt.Tests;

[CollectionDefinition(Name)]
public sealed class KrptPostgresCollection : ICollectionFixture<KrptPostgresFixture>
{
    public const string Name = "KRPT isolated PostgreSQL";
}

public sealed class KrptPostgresFixture : IAsyncLifetime
{
    public PostgreSqlContainer Container { get; } = new PostgreSqlBuilder()
        .WithImage("postgres:16-alpine").Build();

    public NpgsqlDataSource CreateDataSource() => NpgsqlDataSource.Create(Container.GetConnectionString());

    public async Task InitializeAsync()
    {
        await Container.StartAsync();
        await using var context = new KrptTestDbContext(new DbContextOptionsBuilder<KrptTestDbContext>()
            .UseKoreDb(Container.GetConnectionString()).Options);
        await context.Database.EnsureCreatedAsync();
    }

    public Task DisposeAsync() => Container.DisposeAsync().AsTask();

    private sealed class KrptTestDbContext(DbContextOptions<KrptTestDbContext> options) : DbContext(options)
    {
        protected override void OnModelCreating(ModelBuilder modelBuilder)
        {
            modelBuilder.ApplyConfiguration(new IdempotencyRecordConfiguration());
            modelBuilder.ApplyConfiguration(new OutboxMessageConfiguration());
        }
    }
}