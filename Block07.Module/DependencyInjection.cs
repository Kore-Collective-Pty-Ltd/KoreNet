using Block07.Module.Data;
using Block07.Module.Services;
using Common.Fabric.Clients;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using KoreNet.Common.Persistence;

namespace Block07.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddBlock07Services(this IServiceCollection services, IConfiguration configuration)
    {
        // Block07 extinguishment ledger persistence (PostgreSQL via EF Core).
        // A context factory is used because the ledger service is a singleton.
        var connectionString = configuration.GetConnectionString("Block07Db")
            ?? Environment.GetEnvironmentVariable("BLOCK07_DB_CONNECTION_STRING")
            ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
            ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_block07;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? ""};SSL Mode=Require;Trust Server Certificate=true";
        services.AddDbContextFactory<Block07DbContext>(options =>
            options.UseKoreDb(connectionString, configuration, npgsql: npgsqlOptions =>
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "block07"), sqlserver: npgsqlOptions =>
                npgsqlOptions.MigrationsHistoryTable("__EFMigrationsHistory", "block07")));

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
