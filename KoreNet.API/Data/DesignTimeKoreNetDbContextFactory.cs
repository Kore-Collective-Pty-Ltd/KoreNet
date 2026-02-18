using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.API.Data
{
    public class DesignTimeKoreNetDbContextFactory : IDesignTimeDbContextFactory<KoreNetDbContext>
    {
        public KoreNetDbContext CreateDbContext(string[] args)
        {
            var optionsBuilder = new DbContextOptionsBuilder<KoreNetDbContext>();
            var connectionString = Environment.GetEnvironmentVariable("KORENET_API_DB_CONNECTION")
                ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING") ?? "Host=" + (Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com") + ";Database=" + (Environment.GetEnvironmentVariable("POSTGRES_DB") ?? "korenet_fabric") + ";Username=" + (Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin") + ";Password=" + (Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "") + ";Ssl Mode=Require";
            optionsBuilder.UseNpgsql(connectionString);
            return new KoreNetDbContext(optionsBuilder.Options);
        }
    }
}
