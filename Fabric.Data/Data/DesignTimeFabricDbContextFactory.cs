using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            var cs = Environment.GetEnvironmentVariable("KORENET_SQLSERVER_CONNECTION") 
                     ?? "Server=localhost;Database=korenet;User Id=sa;Password=Your_strong_password123;TrustServerCertificate=True;";
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseSqlServer(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}
