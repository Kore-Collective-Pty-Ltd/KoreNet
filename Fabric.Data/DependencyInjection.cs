using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Repositories;
using Fabric.Data.Repositories.Impl;
using Fabric.Data.Services;
using Common.Fabric;

namespace Fabric.Data
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddFabricData(this IServiceCollection services, IConfiguration cfg)
        {

            services.AddDbContext<FabricDbContext>(o =>
                o.UseNpgsql(cfg.GetConnectionString("FabricDb")));
            services.AddScoped<IVaultRepository, VaultRepository>();
            services.AddScoped<IIdentityRepository, IdentityRepository>();
            services.AddScoped<IValueRepository, ValueRepository>();
            services.AddScoped<ISequenceRepository, SequenceRepository>();
            services.AddScoped<IBankAccountPairingRepository, BankAccountPairingRepository>();
            services.AddScoped<IULLRepository, ULLRepository>();
            services.AddScoped<IStagedTransactionRepository, StagedTransactionRepository>();
            services.AddScoped<INostroRepository, NostroRepository>();

            services.AddScoped<VaultGrpcService>();
            services.AddScoped<IdentityGrpcService>();
            services.AddScoped<ValuesGrpcService>();
            services.AddScoped<SequenceGrpcService>();
            services.AddScoped<NostroGrpcService>();
            services.AddScoped<IKoreGuidRegistryService, KoreGuidRegistryService>();
            services.AddHttpClient<IMinimalSamosSettlementClient, MinimalSamosSettlementClient>();
            services.AddScoped<RealTreasuryTransferService>();

            services.AddScoped<IKRPTCleanupService, KRPTCleanupService>();
            services.AddScoped<ISentinelOperatorPruneService, SentinelOperatorPruneService>();

            return services;
        }
    }
}
