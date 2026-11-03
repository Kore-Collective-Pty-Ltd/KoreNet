using Block07.Module.Services;
using Common.Fabric.Clients;
using Fabric.Data;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;

namespace Block07.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBlock07Services(this IServiceCollection services, IConfiguration configuration)
    {
        // Block07 extinguishment ledger persistence — all data access via the Fabric
        // data layer (SQL Server). A context factory is registered as well because the
        // ledger service is a singleton; it reuses the DbContextOptions that
        // AddFabricData registers (same FabricDb connection resolution).
        services.AddFabricData(configuration);
        services.AddDbContextFactory<FabricDbContext>();

        // IFabricClient (gRPC to Fabric.Data) — singleton so the singleton ledger service can
        // anchor extinguishment audit hashes through Fabric without crossing into other modules.
        services.AddSingleton<IFabricClient>(_ =>
        {
            var grpcEndpoint = configuration["GrpcServices:FabricData"]
                ?? Environment.GetEnvironmentVariable("FABRIC_GRPC_ENDPOINT")
                ?? "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";
            return new FabricGrpcClient(grpcEndpoint);
        });

        services.AddSingleton<IExtinguishmentLedgerService, ExtinguishmentLedgerService>();
        services.AddSingleton<IBlock07AuditService, Block07AuditService>();
        return services;
    }
}
