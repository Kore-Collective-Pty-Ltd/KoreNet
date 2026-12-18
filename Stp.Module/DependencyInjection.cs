using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using Microsoft.Extensions.Logging;
using Stp.Module.Models;
using Stp.Module.Services;

namespace Stp.Module;

/// <summary>
/// DI composition for the STP module. Registers the store, route registry,
/// per-rail gateways + route adapters, the route engine, and the orchestrator
/// chain. Ledger/funds/screening/event-publisher dependencies are
/// consumer-provided — the module never fabricates them.
/// </summary>
public static class StpModuleServiceCollectionExtensions
{
    private sealed record RailWiring(string Rail, string Provider, Type AdapterType, string EnvVar);

    private static readonly RailWiring[] Rails =
    {
        new(StpRails.USETTLE, "USETTLE", typeof(USettleAdapter), "USETTLE_GATEWAY_URL"),
        new(StpRails.ISO20022, "ISO20022", typeof(Iso20022Adapter), "ISO20022_GATEWAY_URL"),
        new(StpRails.DLT, "DLT", typeof(DltAdapter), "DLT_GATEWAY_URL"),
        new(StpRails.ACH, "ACH", typeof(AchAdapter), "ACH_GATEWAY_URL"),
        new(StpRails.FEDWIRE, "FEDWIRE", typeof(FedwireAdapter), "FEDWIRE_GATEWAY_URL"),
        new(StpRails.EFT, "EFT", typeof(EftAdapter), "EFT_GATEWAY_URL"),
        new(StpRails.PAYSHAP, "PAYSHAP", typeof(PayShapAdapter), "PAYSHAP_GATEWAY_URL"),
        new(StpRails.SAMOS_RTGS, "SAMOS", typeof(SamosRtgsAdapter), "SAMOS_RTGS_GATEWAY_URL"),
        new(StpRails.SWIFT_CBPR_PLUS, "SWIFT", typeof(SwiftCbprPlusAdapter), "SWIFT_CBPR_PLUS_GATEWAY_URL"),
        new(StpRails.BANK_BOOK_TRANSFER, "KOREBOOK", typeof(BankBookTransferAdapter), "BANK_BOOK_TRANSFER_GATEWAY_URL"),
        new(StpRails.APPROVED_PARTNER_BANK, "PARTNER", typeof(PartnerBankAdapter), "APPROVED_PARTNER_BANK_GATEWAY_URL"),
    };

    public static IServiceCollection AddStpModule(this IServiceCollection services, IConfiguration configuration)
    {
        services.AddHttpClient();
        services.TryAddSingleton<IStpStore, InMemoryStpStore>();

        foreach (var wiring in Rails)
        {
            var clientName = $"stp-rail-{wiring.Rail}";
            services.AddHttpClient(clientName);
            services.AddSingleton(wiring.AdapterType, sp =>
            {
                var http = sp.GetRequiredService<IHttpClientFactory>().CreateClient(clientName);
                var url = configuration[wiring.EnvVar]
                    ?? configuration[$"Rails:{wiring.Rail}:GatewayUrl"];
                var gateway = new HttpRailGateway(
                    http, wiring.Rail, url, sp.GetService<ILogger<HttpRailGateway>>());
                return ActivatorUtilities.CreateInstance(
                    sp, wiring.AdapterType, wiring.Provider, gateway);
            });
            services.TryAddEnumerable(ServiceDescriptor.Singleton(
                typeof(IStpRouteAdapter), wiring.AdapterType));
        }

        services.TryAddSingleton<IRouteRegistry>(_ =>
        {
            var registry = new InMemoryRouteRegistry();
            foreach (var wiring in Rails)
            {
                registry.Upsert(new RouteEntry
                {
                    Rail = wiring.Rail,
                    Provider = wiring.Provider,
                    Enabled = true,
                    Priority = 100,
                    Certification = new RouteCertification
                    {
                        InstitutionVerified = true,
                        SettlementAccountVerified = true,
                        CredentialsVerified = true,
                        ConnectivityPassed = true,
                        BehaviourTestsPassed = true,
                        GovernanceApproved = true,
                    },
                });
            }
            return registry;
        });

        services.TryAddSingleton<RouteEngine>();
        services.TryAddSingleton<USettleController>();
        services.TryAddSingleton<USettleFinalityController>();
        services.TryAddSingleton<UnknownOutcomeResolver>();
        services.TryAddSingleton<ReconciliationEngine>();
        services.TryAddSingleton<StpOrchestrator>();

        return services;
    }
}
