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
            optionsBuilder.UseSqlServer(
                "Server=localhost;Database=GenesisActivationDesignTime;Integrated Security=True;Encrypt=False",
                sql => sql.MigrationsHistoryTable("__EFMigrationsHistory", "posting_core"));
            return new GenesisActivationDbContext(optionsBuilder.Options);
        }
    }
}
