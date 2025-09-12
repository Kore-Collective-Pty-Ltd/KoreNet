using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("KORENET_POSTGRESQL_CONNECTION")
                     ?? "Host=localhost;Database=korenet;Username=postgres;Password=postgres123;";
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseNpgsql(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}
