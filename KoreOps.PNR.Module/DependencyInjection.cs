using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;

namespace KoreOps.PNR.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddKoreOpsPnrControlPlane(this IServiceCollection services)
    {
        services.AddSingleton<IPnrGoLiveStatePersistence, FilePnrGoLiveStatePersistence>();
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
        services.AddHttpClient<IPnrOracleProofSource, KoreChainReserveAttestationProofSource>();
        services.AddScoped<IEmergencyPayrollRosterLoader, EmergencyPayrollRosterLoader>();
        services.AddScoped<IPnrEmergencyPayrollOrchestrator, PnrEmergencyPayrollOrchestrator>();
        services.AddHttpClient<IPnrEmergencyPayrollCrmClient, PnrEmergencyPayrollCrmClient>();
        services.AddHttpClient<IPnrEmergencyPayrollPaymentRailExecutor, PnrEmergencyPayrollPaymentRailExecutor>();

        // Slice E: PNR preflight gate on the bus — subscribe to payment/settlement
        // error topics, republish as LICK-signed pnr.policy.violation, optionally
        // auto-arm kill-switch on CRITICAL floods.
        services.AddSingleton(sp => PnrErrorBusConsumerOptions.FromConfiguration(
            sp.GetRequiredService<IConfiguration>()));
        services.AddHostedService<PnrErrorBusConsumerService>();

        // ExecutionAgent: first consumer of pnr.approval.approved. Delegates to
        // the canonical gated executor (ExecutePaymentsAsync), honours the
        // kill-switch fail-closed, and routes failures to korenet-payment-errors.
        services.AddSingleton(sp => PnrExecutionAgentConsumerOptions.FromConfiguration(
            sp.GetRequiredService<IConfiguration>()));
        services.AddHostedService<PnrExecutionAgentConsumerService>();
        return services;
    }
}
