using Fabric.Data;
using Fabric.Data.Data;
using Fabric.Data.Repositories;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Logging;
using PaymentFinality.Module.Services;
using PaymentFinality.Module.Services.External;
using Common.Fabric.Services;
using StackExchange.Redis;

namespace PaymentFinality.Module
{
    /// <summary>
    /// Dependency injection configuration for Payment Finality module.
    /// 
    /// Version 7.7.7 - Production Ready
    
    /// All services use real external integrations.
    /// 
    /// Uses Azure managed services:
    /// - Azure PostgreSQL for database
    /// - Azure Cache for Redis for caching
    /// - Azure Service Bus for messaging (no RabbitMQ)
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds Payment Finality services to the service collection.
        
        /// Uses Azure managed services for all infrastructure.
        /// </summary>
        public static IServiceCollection AddPaymentFinalityModule(this IServiceCollection services, IConfiguration configuration)
        {
            // Data access is via the shared Fabric store (SQL Server). The
            // module's private PaymentFinalityDbContext was folded into
            // FabricDbContext (finality schema); AddFabricData resolves the
            // FabricDb connection string and fails closed when it is absent.
            services.AddFabricData(configuration);

            // The PaymentFinalityDbContext shim still resolves as its own
            // service type (PaymentFinalityService and peers take it by
            // name). Rebuild its options from the registered FabricDbContext
            // options so both contexts share the same store and schema.
            services.AddScoped(sp =>
            {
                var builder = new DbContextOptionsBuilder<PaymentFinalityDbContext>();
                foreach (var extension in sp.GetRequiredService<DbContextOptions<FabricDbContext>>().Extensions)
                {
                    ((IDbContextOptionsBuilderInfrastructure)builder).AddOrUpdateExtension(extension);
                }
                return new PaymentFinalityDbContext(builder.Options);
            });

            // Configure Azure Cache for Redis (never in-cluster Redis pods)
            var redisConnectionString = configuration.GetConnectionString("Redis")
                ?? configuration["REDIS_CONNECTION_STRING"]
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Redis connection string must be configured for PaymentFinality caching.");

            services.AddSingleton<IConnectionMultiplexer>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<ConnectionMultiplexer>>();
                try
                {
                    var connection = ConnectionMultiplexer.Connect(redisConnectionString);
                    logger.LogInformation("Connected to Azure Cache for Redis");
                    return connection;
                }
                catch (Exception ex)
                {
                    logger.LogWarning(ex, "Failed to connect to Azure Cache for Redis. Caching will be disabled.");
                    throw;
                }
            });

            // Configure Azure Service Bus connection string (no RabbitMQ)
            var serviceBusConnectionString = configuration.GetConnectionString("ServiceBus")
                ?? configuration["SERVICEBUS_CONNECTION_STRING"]
                ?? configuration.GetConnectionString("AzureServiceBus")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Service Bus connection string must be configured for PaymentFinality notifications.");

            // Register FinalityNotificationService with Azure Service Bus connection
            services.AddScoped<IFinalityNotificationService>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<FinalityNotificationService>>();
                return new FinalityNotificationService(logger, serviceBusConnectionString);
            });

            // Register external service implementations - REAL services, no mocks
            services.AddScoped<INostroBalanceService, NostroBalanceService>();
            services.AddScoped<IGLBalanceService, GLBalanceService>();
            services.AddScoped<ISubledgerBalanceService, SubledgerBalanceService>();
            services.AddScoped<ICustomerPortalService, CustomerPortalService>();
            services.AddScoped<ILegalOwnershipService, LegalOwnershipService>();
            services.AddScoped<ISettlementArtifactService, SettlementArtifactService>();

            // Bank-evidence verification port for settlement/finality claims.
            // TryAdd so a host that registers its own implementation keeps it;
            // the default reads settlement.inward_confirmations via FabricDbContext.
            services.TryAddScoped<IBankConfirmationLookup, InwardConfirmationLookup>();

            // Register core services
            services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
            services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
            services.AddScoped<IPostingSentinelService, PostingSentinelService>();
            services.AddScoped<IBookingClassificationService, BookingClassificationService>();
            services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();
            services.AddScoped<IRtnFinalityProjectionService, RtnFinalityProjectionService>();

            // Register parallel processor service - "paralel 30" implementation
            services.AddScoped<IParallelFinalityProcessorService, ParallelFinalityProcessorService>();

            // RTN two-ACK evidence -> payment_finalities projection
            services.AddScoped<IRtnFinalityProjectionService, RtnFinalityProjectionService>();

            return services;
        }
    }
}
