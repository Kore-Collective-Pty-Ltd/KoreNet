using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.GenesisFinalization.Infrastructure.Persistence;

public sealed class DesignTimeGenesisDbContextFactory : IDesignTimeDbContextFactory<GenesisDbContext>
{
    public GenesisDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<GenesisDbContext>();
        optionsBuilder.UseNpgsql("Host=localhost;Database=korenet_genesis;Username=postgres;Password=postgres");
        return new GenesisDbContext(optionsBuilder.Options);
    }
}
