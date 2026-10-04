using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Data
{
    public class DesignTimeKoreNetDbContextFactory : IDesignTimeDbContextFactory<KoreNetDbContext>
    {
        public KoreNetDbContext CreateDbContext(string[] args)
        {
            var optionsBuilder = new DbContextOptionsBuilder<KoreNetDbContext>();
            var connectionString = Environment.GetEnvironmentVariable("KORENET_API_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set POSTGRES_CONNECTION_STRING for EF migrations.");
            optionsBuilder.UseKoreDb(connectionString);
            return new KoreNetDbContext(optionsBuilder.Options);
        }
    }
}
