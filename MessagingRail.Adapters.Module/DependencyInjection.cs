using MessagingRail.Adapters.Module.Abstractions;
using MessagingRail.Adapters.Module.Adapters;
using MessagingRail.Adapters.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace MessagingRail.Adapters.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddMessagingRailAdapters(this IServiceCollection services)
    {
        services.AddHttpClient<ACHAdapter>();
        services.AddHttpClient<FIXAdapter>();
        services.AddHttpClient<FpMLAdapter>();
        services.AddHttpClient<CardSettlementAdapter>();
        services.AddHttpClient<RTGSAdapter>();
        services.AddHttpClient<PASAAdapter>();
        services.AddHttpClient<SEPAAdapter>();
        services.AddHttpClient<FedwireAdapter>();
        services.AddHttpClient<CHAPSAdapter>();
        services.AddHttpClient<PayShapAdapter>();

        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<ACHAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<FIXAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<FpMLAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<CardSettlementAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<RTGSAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<PASAAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<SEPAAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<FedwireAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<CHAPSAdapter>());
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<PayShapAdapter>());

        services.AddHttpClient(nameof(MessagingRailObApiGatewayService));
        services.AddScoped<IMessagingRailObApiGatewayService, MessagingRailObApiGatewayService>();

        return services;
    }
}
