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
            ?? "Server=localhost,1433;Database=eternal_gateway;User Id=sa;Password=Korenet-dev-Strong1!;Encrypt=True;TrustServerCertificate=True";

        var options = new DbContextOptionsBuilder<EternalGatewayDbContext>()
            .UseKoreDb(connectionString)
            .Options;

        return new EternalGatewayDbContext(options);
    }
}
