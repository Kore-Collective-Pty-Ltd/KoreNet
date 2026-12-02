using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Stp.Module.Adapters;
using Stp.Module.Models;

namespace Stp.Module.Services;

public static class StpServiceCollectionExtensions
{
    /// <summary>
    /// Register the STP engine with the reference in-memory store/ledger and the
    /// eleven certified rail adapters. Production hosts replace the store and
    /// ledger with durable implementations and bind real transport into the
    /// adapter dispatch seam — the contracts are identical.
    /// Beneficiary registry, funds service, compliance screener and the event
    /// publisher are supplied by the host.
    /// </summary>
    public static IServiceCollection AddStpEngine(this IServiceCollection services)
    {
        services.AddSingleton<IStpStore, InMemoryStpStore>();
        services.AddSingleton<IRouteRegistry, InMemoryRouteRegistry>();
        services.AddSingleton<IKoreLedgerWriter, InMemoryKoreLedgerWriter>();
        services.AddSingleton<USettleFinalityController>();
        services.AddSingleton<ReconciliationEngine>();
        services.AddSingleton<UnknownOutcomeResolver>();
        services.AddSingleton<RouteEngine>();
        services.AddSingleton<StpOrchestrator>();

        // Eleven unified rail adapters (handoff routeEngine.supportedAdapters).
        services.AddSingleton<IRouteAdapter, USettleAdapter>();
        services.AddSingleton<IRouteAdapter, Iso20022Adapter>();
        services.AddSingleton<IRouteAdapter, DltAdapter>();
        services.AddSingleton<IRouteAdapter, AchAdapter>();
        services.AddSingleton<IRouteAdapter, FedwireAdapter>();
        services.AddSingleton<IRouteAdapter, EftAdapter>();
        services.AddSingleton<IRouteAdapter, PayShapAdapter>();
        services.AddSingleton<IRouteAdapter, SamosRtgsAdapter>();
        services.AddSingleton<IRouteAdapter, SwiftCbprPlusAdapter>();
        services.AddSingleton<IRouteAdapter, BankBookTransferAdapter>();
        services.AddSingleton<IRouteAdapter>(_ => new ApprovedPartnerBankAdapter("PARTNER"));

        // Mandatory control chain, in execution order.
        services.AddSingleton<IStpControl, CanonicalShapeControl>();
        services.AddSingleton<IStpControl, BeneficiaryControl>();
        services.AddSingleton<IStpControl, DestinationControl>();
        services.AddSingleton<IStpControl, FundsControl>();
        services.AddSingleton<IStpControl, ComplianceControl>();
        return services;
    }
}
