using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

namespace KoreOps.PNR.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreOpsPnrControlPlane(this IServiceCollection services)
    {
        services.AddSingleton<IPnrGoLiveStateStore, PnrGoLiveStateStore>();
        services.AddSingleton<IEmergencyPayrollStateStore, EmergencyPayrollStateStore>();
        services.AddHostedService<PnrGoLiveBootstrapHostedService>();
        services.AddScoped<IPnrShadowAttestationValidator, PnrShadowAttestationValidator>();
        services.AddScoped<IPnrEventBusPublisher, PnrEventBusPublisher>();
        services.AddScoped<IPnrExecutionGateService, PnrExecutionGateService>();
        services.AddScoped<IPnrGoLiveArmingService, PnrGoLiveArmingService>();
        services.AddScoped<IPnrKillSwitchService, PnrKillSwitchService>();
        services.AddScoped<IPnrDay1AttestationService, PnrDay1AttestationService>();
        services.AddHttpClient<IPnrCrmGoLiveAnchoringClient, PnrCrmGoLiveAnchoringClient>();
        services.AddScoped<IEmergencyPayrollRosterLoader, EmergencyPayrollRosterLoader>();
        services.AddScoped<IPnrEmergencyPayrollOrchestrator, PnrEmergencyPayrollOrchestrator>();
        services.AddHttpClient<IPnrEmergencyPayrollCrmClient, PnrEmergencyPayrollCrmClient>();
        services.AddHttpClient<IPnrEmergencyPayrollPaymentRailExecutor, PnrEmergencyPayrollPaymentRailExecutor>();
        return services;
    }
}
