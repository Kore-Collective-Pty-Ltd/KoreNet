using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Common.Fabric.Genesis.Persistence
{
    /// <summary>
    /// Design-time factory so `dotnet ef` can scaffold migrations for
    /// <see cref="GenesisActivationDbContext"/> without a live connection string.
    /// </summary>
    public sealed class DesignTimeGenesisActivationDbContextFactory
        : IDesignTimeDbContextFactory<GenesisActivationDbContext>
    {
        public GenesisActivationDbContext CreateDbContext(string[] args)
        {
            var optionsBuilder = new DbContextOptionsBuilder<GenesisActivationDbContext>();
            var connectionString =
                Environment.GetEnvironmentVariable("GENESIS_ACTIVATION_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? "Server=localhost;Database=GenesisActivationDesignTime;Integrated Security=True;Encrypt=False";
            optionsBuilder.UseSqlServer(
                connectionString,
                sql => sql.MigrationsHistoryTable("__EFMigrationsHistory", "posting_core"));
            return new GenesisActivationDbContext(optionsBuilder.Options);
        }
    }
}
