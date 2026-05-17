using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace KoreOps.PNR.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreOpsPnrControlPlane(this IServiceCollection services)
    {
        services.AddSingleton<IPnrGoLiveStateStore, PnrGoLiveStateStore>();
        services.AddScoped<IPnrShadowAttestationValidator, PnrShadowAttestationValidator>();
        services.AddScoped<IPnrEventBusPublisher, PnrEventBusPublisher>();
        services.AddScoped<IPnrExecutionGateService, PnrExecutionGateService>();
        services.AddScoped<IPnrGoLiveArmingService, PnrGoLiveArmingService>();
        return services;
    }
}
