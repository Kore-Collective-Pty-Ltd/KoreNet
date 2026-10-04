using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.GenesisFinalization.Infrastructure.Persistence;

public sealed class DesignTimeGenesisDbContextFactory : IDesignTimeDbContextFactory<GenesisDbContext>
{
    public GenesisDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<GenesisDbContext>();
        optionsBuilder.UseKoreDb("Host=localhost;Database=korenet_genesis;Username=postgres;Password=postgres");
        return new GenesisDbContext(optionsBuilder.Options);
    }
}
