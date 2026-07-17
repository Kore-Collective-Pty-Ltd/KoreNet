using InternationalReceptors.Module.Config;
using InternationalReceptors.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace InternationalReceptors.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddInternationalReceptorsModule(this IServiceCollection services, IConfiguration configuration)
    {
        var config = new InternationalReceptorsConfig();
        configuration.GetSection("InternationalReceptors").Bind(config);
        services.AddSingleton(config);
        services.AddSingleton(config.ComplianceGate);

        services.AddScoped<IInboundFundReceptorService, InboundFundReceptorService>();
        services.AddScoped<IOutboundFundReceptorService, OutboundFundReceptorService>();
        services.AddScoped<IDebitedDeliveryService, DebitedDeliveryService>();
        services.AddScoped<IComplianceGateService, ComplianceGateService>();
        services.AddSingleton<IReceptorPortManagerService, ReceptorPortManagerService>();

        return services;
    }
}
