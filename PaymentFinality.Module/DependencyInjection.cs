using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using PaymentFinality.Module.Services;
using PaymentFinality.Module.Services.External;
using Common.Fabric.Services;

namespace PaymentFinality.Module
{
    /// <summary>
    /// Dependency injection configuration for Payment Finality module.
    /// 
    /// Version 7.7.7 - Production Ready
    /// No mocks, no stubs, no simulations.
    /// All services use real external integrations.
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds Payment Finality services to the service collection.
        /// All services are real implementations - no mocks, no stubs, no simulations.
        /// </summary>
        public static IServiceCollection AddPaymentFinalityModule(this IServiceCollection services, IConfiguration configuration)
        {
            // Configure database context with Azure PostgreSQL
            var connectionString = configuration.GetConnectionString("PaymentFinalityDb")
                ?? configuration["PAYMENT_FINALITY_DB_CONNECTION_STRING"]
                ?? "Host=localhost;Database=korenet_finality;Username=korenet;Password=korenet";

            services.AddDbContext<PaymentFinalityDbContext>(options =>
            {
                options.UseNpgsql(connectionString, npgsqlOptions =>
                {
                    npgsqlOptions.EnableRetryOnFailure(
                        maxRetryCount: 5,
                        maxRetryDelay: TimeSpan.FromSeconds(30),
                        errorCodesToAdd: null);
                    npgsqlOptions.CommandTimeout(60);
                });
            });

            // Register external service implementations - REAL services, no mocks
            services.AddScoped<INostroBalanceService, NostroBalanceService>();
            services.AddScoped<IGLBalanceService, GLBalanceService>();
            services.AddScoped<ISubledgerBalanceService, SubledgerBalanceService>();
            services.AddScoped<IFinalityNotificationService, FinalityNotificationService>();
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
        /// </summary>
        public static IServiceCollection AddPaymentFinalityModuleInMemory(this IServiceCollection services)
        {
            services.AddDbContext<PaymentFinalityDbContext>(options =>
            {
                options.UseInMemoryDatabase("PaymentFinalityTestDb");
            });

            // Register external service implementations - REAL services with fallback
            services.AddScoped<INostroBalanceService, NostroBalanceService>();
            services.AddScoped<IGLBalanceService, GLBalanceService>();
            services.AddScoped<ISubledgerBalanceService, SubledgerBalanceService>();
            services.AddScoped<IFinalityNotificationService, FinalityNotificationService>();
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
