using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace BlockchainMonitor.Module.Data;

/// <summary>Design-time factory so `dotnet ef migrations` can build the model without the app host.</summary>
public class DesignTimeBlockchainMonitorDbContextFactory : IDesignTimeDbContextFactory<BlockchainMonitorDbContext>
{
    public BlockchainMonitorDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<BlockchainMonitorDbContext>();
        var connectionString = Environment.GetEnvironmentVariable("BLOCKCHAINMONITOR_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("KORENET_SQL_SERVER_CONNECTION_STRING")
            ?? throw new InvalidOperationException(
                "Set BLOCKCHAINMONITOR_DB_CONNECTION_STRING or POSTGRES_CONNECTION_STRING for EF migrations; " +
                "under the sqlserver provider set KORENET_SQL_CONNECTION_STRING or KORENET_SQL_SERVER_CONNECTION_STRING.");
        optionsBuilder.UseKoreDb(connectionString, npgsql: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "blockchainmonitor");
        }, sqlserver: npgsqlOptions =>
        {
            npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "blockchainmonitor");
        });
        return new BlockchainMonitorDbContext(optionsBuilder.Options);
    }
}
