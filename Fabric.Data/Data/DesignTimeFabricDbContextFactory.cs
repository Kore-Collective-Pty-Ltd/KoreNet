using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Fabric.Data.Data
{
    public class DesignTimeFabricDbContextFactory : IDesignTimeDbContextFactory<FabricDbContext>
    {
        public FabricDbContext CreateDbContext(string[] args)
        {
            // Always use Azure SQL / SQL Server. Connection string comes from env only;
            // the offline fallback carries no credentials (design-time model building /
            // migrations scaffolding never opens a connection).
            var cs = Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION")
                     ?? Environment.GetEnvironmentVariable("SQL_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                     ?? "Server=localhost;Database=fabric_design;Integrated Security=True;Encrypt=False;TrustServerCertificate=True";
            var opts = new DbContextOptionsBuilder<FabricDbContext>()
                .UseSqlServer(cs)
                .Options;
            return new FabricDbContext(opts);
        }
    }
}
