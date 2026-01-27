using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using PaymentFinality.Module.Services;

namespace PaymentFinality.Module
{
    /// <summary>
    /// Dependency injection configuration for Payment Finality module.
    /// </summary>
    public static class DependencyInjection
    {
        /// <summary>
        /// Adds Payment Finality services to the service collection.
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

            // Register services
            services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
            services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
            services.AddScoped<IPostingSentinelService, PostingSentinelService>();
            services.AddScoped<IBookingClassificationService, BookingClassificationService>();
            services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();

            return services;
        }

        /// <summary>
        /// Adds Payment Finality services with in-memory database for testing.
        /// </summary>
        public static IServiceCollection AddPaymentFinalityModuleInMemory(this IServiceCollection services)
        {
            services.AddDbContext<PaymentFinalityDbContext>(options =>
            {
                options.UseInMemoryDatabase("PaymentFinalityTestDb");
            });

            // Register services
            services.AddScoped<IPaymentFinalityService, PaymentFinalityService>();
            services.AddScoped<ISettlementSentinelService, SettlementSentinelService>();
            services.AddScoped<IPostingSentinelService, PostingSentinelService>();
            services.AddScoped<IBookingClassificationService, BookingClassificationService>();
            services.AddScoped<IReconciliationEngineService, ReconciliationEngineService>();

            return services;
        }
    }
}
