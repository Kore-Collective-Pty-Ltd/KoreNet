using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace Sentinel.Inbound.Module.Data;

public class DesignTimeSentinelInboundDbContextFactory : IDesignTimeDbContextFactory<SentinelInboundDbContext>
{
    public SentinelInboundDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<SentinelInboundDbContext>();
        optionsBuilder.UseSqlServer("Server=localhost;Database=SentinelInbound_Design;Trusted_Connection=True;TrustServerCertificate=True;");
        return new SentinelInboundDbContext(optionsBuilder.Options);
    }
}
