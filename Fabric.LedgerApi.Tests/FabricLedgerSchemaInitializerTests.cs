using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.LedgerApi.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Xunit;
using KoreNet.Common.Persistence;

namespace Fabric.LedgerApi.Tests;

public class FabricLedgerSchemaInitializerTests
{
    [Fact]
    public async Task InitializeAsync_DoesNotTreatTheDdlAsACompositeFormatString()
    {
        // The DDL declares jsonb columns with a '{}' default. ExecuteSqlRaw runs the SQL through
        // string.Format, which reads '{' as a placeholder and throws before opening a connection.
        // KoreDb defaults to SQL Server; the legacy PostgreSQL path must be selected explicitly.
        var cfg = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["KoreDb:Provider"] = "postgres" })
            .Build();
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseKoreDb("Host=127.0.0.1;Port=1;Database=unreachable;Username=none;Password=none;Timeout=1;Command Timeout=1", cfg)
            .Options;

        await using var db = new FabricDbContext(options);

        var thrown = await Record.ExceptionAsync(() => FabricLedgerSchemaInitializer.InitializeAsync(db));

        // Reaching the unreachable host proves the statement was built verbatim.
        Assert.NotNull(thrown);
        Assert.IsNotType<FormatException>(thrown);
    }

    [Fact]
    public async Task InitializeAsync_IsANoOpForTheInMemoryProvider()
    {
        // Why the rest of the suite never caught the above: it runs entirely on InMemory.
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(nameof(InitializeAsync_IsANoOpForTheInMemoryProvider))
            .Options;

        await using var db = new FabricDbContext(options);

        await FabricLedgerSchemaInitializer.InitializeAsync(db);
    }
}
