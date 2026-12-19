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
        // Bank-side settlement extension: presettlement poster, bank-ack gate,
        // sovereign orchestration (Eternal Dragon Kingdom + Emperor Satoshi).
        services.AddSingleton<IBankSidePoster, InMemoryBankSidePoster>();
        services.AddSingleton<IBankAckSource, StoreBankAckSource>();
        services.AddSingleton<ISettlementOrchestratorAgents, ManifestSettlementOrchestratorAgents>();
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


    /// <summary>
    /// Register the STP engine with REAL fleet bindings: SQL persistence
    /// (transfer store, KoreLedger, route registry — durable across restarts),
    /// certified rail clients bound into the adapter dispatch seam (messaging-rail
    /// trunks, koreiso20022, koreswiftnet, korechain-settlement, korebank-ledger),
    /// and real host integrations (KoreID beneficiary registry + watchlist
    /// screening, ledger funds service). No reference implementations, no stubs.
    /// </summary>
    public static IServiceCollection AddStpFleetEngine(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<Stp.Module.Fleet.FleetOptions>(configuration.GetSection("Stp:Fleet"));
        services.AddHttpClient("fleet", c => c.Timeout = TimeSpan.FromSeconds(30));
        services.AddSingleton<Stp.Module.Fleet.FleetHttp>();

        // SQL persistence — fail-closed: no in-memory fallback.
        services.AddSingleton<Stp.Module.Persistence.SqlStpStore>();
        services.AddSingleton<IStpStore>(sp => sp.GetRequiredService<Stp.Module.Persistence.SqlStpStore>());
        services.AddSingleton<Stp.Module.Persistence.SqlKoreLedgerWriter>();
        services.AddSingleton<IKoreLedgerWriter>(sp => sp.GetRequiredService<Stp.Module.Persistence.SqlKoreLedgerWriter>());
        services.AddSingleton<Stp.Module.Persistence.SqlRouteRegistry>();
        services.AddSingleton<IRouteRegistry>(sp => sp.GetRequiredService<Stp.Module.Persistence.SqlRouteRegistry>());

        services.AddSingleton<USettleFinalityController>();
        services.AddSingleton<ReconciliationEngine>();
        services.AddSingleton<UnknownOutcomeResolver>();
        services.AddSingleton<RouteEngine>();

        // Bank-side settlement extension — real fleet bindings: bank GL/account
        // posting seam with DLT failover, store+upstream bank-ack evidence, and
        // Eternal Dragon Kingdom + Emperor Satoshi orchestration on every payment.
        services.AddSingleton<IBankSidePoster, Stp.Module.Fleet.FleetBankSidePoster>();
        services.AddSingleton<IBankAckSource, Stp.Module.Fleet.FleetBankAckSource>();
        services.AddSingleton<ISettlementOrchestratorAgents, Stp.Module.Fleet.FleetSettlementOrchestratorAgents>();
        services.AddSingleton<StpOrchestrator>();
        services.AddHostedService<ReconciliationMonitor>();

        // Certified real rail clients bound into the adapter dispatch seam.
        services.AddSingleton<IRouteAdapter, USettleAdapter>(); // intra-Kore finality rail — settlement IS internal
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetIso20022Adapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetDltAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetAchAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetFedwireAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetEftAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetPayShapAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetSamosRtgsAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetSwiftCbprPlusAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetBookTransferAdapter>();
        services.AddSingleton<IRouteAdapter, Stp.Module.Fleet.FleetPartnerBankAdapter>();

        // Real host integrations — KoreID platform + ledger funds + watchlist compliance.
        services.AddSingleton<IBeneficiaryRegistry, Stp.Module.Fleet.FleetBeneficiaryRegistry>();
        services.AddSingleton<IFundsService, Stp.Module.Fleet.LedgerFundsService>();
        services.AddSingleton<IComplianceScreener, Stp.Module.Fleet.FleetComplianceScreener>();

        // Mandatory control chain, in execution order.
        services.AddSingleton<IStpControl, CanonicalShapeControl>();
        services.AddSingleton<IStpControl, BeneficiaryControl>();
        services.AddSingleton<IStpControl, DestinationControl>();
        services.AddSingleton<IStpControl, FundsControl>();
        services.AddSingleton<IStpControl, ComplianceControl>();
        return services;
    }
}
