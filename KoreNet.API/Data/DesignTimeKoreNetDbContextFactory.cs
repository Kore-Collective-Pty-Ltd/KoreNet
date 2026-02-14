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
                ?? "Host=localhost;Database=korenet_api;Username=postgres;Password=postgres";
            optionsBuilder.UseNpgsql(connectionString);
            return new KoreNetDbContext(optionsBuilder.Options);
        }
    }
}
