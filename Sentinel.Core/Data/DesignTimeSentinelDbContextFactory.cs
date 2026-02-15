using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Core.Data;

public class DesignTimeSentinelDbContextFactory : IDesignTimeDbContextFactory<SentinelDbContext>
{
    public SentinelDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelDbContext>();
        optionsBuilder.UseSqlServer("Server=localhost;Database=SentinelCore_Design;Trusted_Connection=True;TrustServerCertificate=True;");
        return new SentinelDbContext(optionsBuilder.Options);
    }
}
