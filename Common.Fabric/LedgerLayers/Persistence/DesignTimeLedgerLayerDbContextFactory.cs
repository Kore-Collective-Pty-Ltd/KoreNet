using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Common.Fabric.LedgerLayers.Persistence
{
    /// <summary>
    /// Design-time factory so `dotnet ef` can scaffold migrations for
    /// <see cref="LedgerLayerDbContext"/> without a live connection string.
    /// </summary>
    public sealed class DesignTimeLedgerLayerDbContextFactory
        : IDesignTimeDbContextFactory<LedgerLayerDbContext>
    {
        public LedgerLayerDbContext CreateDbContext(string[] args)
        {
            var optionsBuilder = new DbContextOptionsBuilder<LedgerLayerDbContext>();
            var connectionString =
                Environment.GetEnvironmentVariable("LEDGER_LAYERS_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? "Server=localhost;Database=LedgerLayersDesignTime;Integrated Security=True;Encrypt=False";
            optionsBuilder.UseSqlServer(
                connectionString,
                sql => sql.MigrationsHistoryTable("__EFMigrationsHistory", "ledger_layers"));
            return new LedgerLayerDbContext(optionsBuilder.Options);
        }
    }
}
