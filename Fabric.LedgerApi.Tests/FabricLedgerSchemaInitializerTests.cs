using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.LedgerApi.Services;
using Microsoft.EntityFrameworkCore;
using Xunit;

namespace Fabric.LedgerApi.Tests;

public class FabricLedgerSchemaInitializerTests
{
    [Fact]
    public async Task InitializeAsync_DoesNotTreatTheDdlAsACompositeFormatString()
    {
        // The DDL declares nvarchar(max) columns with a '{}' default. ExecuteSqlRaw runs the SQL
        // through string.Format, which reads '{' as a placeholder and throws before opening a
        // connection. UseSqlServer is used directly (not UseKoreDb) so a connection string in
        // the runner's environment can never redirect this test to a real database.
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseSqlServer("Server=tcp:127.0.0.1,1;Database=unreachable;Integrated Security=false;User ID=none;Connect Timeout=1;Encrypt=False")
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
