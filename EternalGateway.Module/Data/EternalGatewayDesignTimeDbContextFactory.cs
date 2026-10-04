using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using KoreNet.Common.Persistence;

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
            .UseKoreDb(connectionString)
            .Options;

        return new EternalGatewayDbContext(options);
    }
}
