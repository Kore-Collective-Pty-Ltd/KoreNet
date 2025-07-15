using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;
using Common.Fabric.Configuration;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;

namespace Common.Fabric
{
    public static class DependencyInjection
    {
        public static IServiceCollection AddCommonFabric(this IServiceCollection services, IConfiguration config)
        {
            services.AddScoped<IEncryptionService, EncryptionService>();
            services.AddScoped<IAuthenticationService, AuthenticationService>();
            services.AddScoped<ILICKKeyService, LICKKeyService>();
            services.AddScoped<Common.Fabric.Configuration.IConfigurationManager, Common.Fabric.Configuration.ConfigurationManager>();
            services.AddScoped<IStructuredLogger, StructuredLogger>();
            services.AddScoped<IMessageBus, MessageBus>();
            services.AddScoped<IAuditTrail, AuditTrail>();
            services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();

            return services;
        }
    }
}
