using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace EternalGateway.Module.Data;

public sealed class EternalGatewayDesignTimeDbContextFactory
    : IDesignTimeDbContextFactory<EternalGatewayDbContext>
{
    public EternalGatewayDbContext CreateDbContext(string[] args)
    {
        var connectionString =
            Environment.GetEnvironmentVariable("ETERNAL_GATEWAY_DB_CONNECTION_STRING")
            ?? "Host=localhost;Database=eternal_gateway;Username=postgres;Password=postgres";

        var options = new DbContextOptionsBuilder<EternalGatewayDbContext>()
            .UseNpgsql(connectionString)
            .Options;

        return new EternalGatewayDbContext(options);
    }
}
