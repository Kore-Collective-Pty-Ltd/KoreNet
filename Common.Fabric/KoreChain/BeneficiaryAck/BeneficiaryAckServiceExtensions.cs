using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Extension methods for registering BeneficiaryAck services in the DI container.
    /// </summary>
    public static class BeneficiaryAckServiceExtensions
    {
        /// <summary>
        /// Adds BeneficiaryAck services to the service collection.
        /// </summary>
        public static IServiceCollection AddBeneficiaryAckServices(
            this IServiceCollection services,
            IConfiguration configuration)
        {
            services.Configure<AckOrchestratorConfig>(
                configuration.GetSection("AckOrchestrator"));

            services.AddSingleton<IAckAuditService, AckAuditService>();
            services.AddSingleton<IAckPolicyEngine, AckPolicyEngine>();
            services.AddSingleton<IBeneficiaryAckService, BeneficiaryAckService>();

            return services;
        }

        /// <summary>
        /// Adds BeneficiaryAck services with custom configuration.
        /// </summary>
        public static IServiceCollection AddBeneficiaryAckServices(
            this IServiceCollection services,
            AckOrchestratorConfig config)
        {
            services.Configure<AckOrchestratorConfig>(options =>
            {
                options.WaitTimeoutSeconds = config.WaitTimeoutSeconds;
                options.RetryCount = config.RetryCount;
                options.RetryIntervalSeconds = config.RetryIntervalSeconds;
                options.EscalateToOperatorAfter = config.EscalateToOperatorAfter;
                options.ForcePolicy = config.ForcePolicy;
                options.KoreChain = config.KoreChain;
            });

            services.AddSingleton<IAckAuditService, AckAuditService>();
            services.AddSingleton<IAckPolicyEngine, AckPolicyEngine>();
            services.AddSingleton<IBeneficiaryAckService, BeneficiaryAckService>();

            return services;
        }
    }
}
