using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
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
    /// Version 7777.7.7 - Production Ready
    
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
            // Configure database context with Azure PostgreSQL (never in-cluster pods)
            var dbConnectionString = configuration.GetConnectionString("PaymentFinalityDb")
                ?? configuration["PAYMENT_FINALITY_DB_CONNECTION_STRING"]
                ?? configuration.GetConnectionString("FabricDb")
                ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: PaymentFinality database connection string must be configured.");

            services.AddDbContext<PaymentFinalityDbContext>(options =>
            {
                options.UseNpgsql(dbConnectionString, npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorCodesToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                });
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

            // Register core services
            services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
            services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
            services.AddScoped<IPostingSentinelService, PostingSentinelService>();
            services.AddScoped<IBookingClassificationService, BookingClassificationService>();
            services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();

            // Register parallel processor service - "paralel 30" implementation
            services.AddScoped<IParallelFinalityProcessorService, ParallelFinalityProcessorService>();

            return services;
        }

        /// <summary>
        /// Adds Payment Finality services with in-memory database for testing.
        /// External services still use real implementations with fallback behavior.
        /// Note: For production, always use AddPaymentFinalityModule with Azure managed services.
        /// </summary>
        public static IServiceCollection AddPaymentFinalityModuleInMemory(this IServiceCollection services)
        {
            services.AddDbContext<PaymentFinalityDbContext>(options =>
            {
                options.UseInMemoryDatabase("PaymentFinalityTestDb");
            });

            // Register FinalityNotificationService without Service Bus for testing
            services.AddScoped<IFinalityNotificationService>(sp =>
            {
                var logger = sp.GetRequiredService<ILogger<FinalityNotificationService>>();
                return new FinalityNotificationService(logger, null); // No Service Bus in test mode
            });

            // Register external service implementations - REAL services with fallback
            services.AddScoped<INostroBalanceService, NostroBalanceService>();
            services.AddScoped<IGLBalanceService, GLBalanceService>();
            services.AddScoped<ISubledgerBalanceService, SubledgerBalanceService>();
            services.AddScoped<ICustomerPortalService, CustomerPortalService>();
            services.AddScoped<ILegalOwnershipService, LegalOwnershipService>();
            services.AddScoped<ISettlementArtifactService, SettlementArtifactService>();

            // Register core services
            services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
            services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
            services.AddScoped<IPostingSentinelService, PostingSentinelService>();
            services.AddScoped<IBookingClassificationService, BookingClassificationService>();
            services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();

            // Register parallel processor service - "paralel 30" implementation
            services.AddScoped<IParallelFinalityProcessorService, ParallelFinalityProcessorService>();

            return services;
        }
    }
}
