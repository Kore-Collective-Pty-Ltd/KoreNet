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
                ?? KoreDb.ResolveConnectionString(null, "KoreNetDbSqlServer")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set KORENET_SQL_CONNECTION_STRING (or POSTGRES_CONNECTION_STRING for the legacy pg arm) for EF migrations.");
            optionsBuilder.UseKoreDb(connectionString);
            return new KoreNetDbContext(optionsBuilder.Options);
        }
    }
}
