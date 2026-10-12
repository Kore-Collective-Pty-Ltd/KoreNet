using KoreNet.Ksscp.Delegation;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Feeds;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Monetary;
using KoreNet.Ksscp.Onboarding;
using KoreNet.Ksscp.Policy;
using KoreNet.Ksscp.Registry;
using KoreNet.Ksscp.Security;
using KoreNet.Ksscp.Services;
using KoreNet.Ksscp.Status;
using KoreNet.Ksscp.Trust;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Ksscp;

public static class DependencyInjection
{
    /// <summary>
    /// Registers the KSSCP constitutional core. The caller MUST register an
    /// <see cref="IKsscpEventSink"/> first — bridged to EventBus/Service Bus in hosts —
    /// because the control plane fails closed rather than operating silently.
    /// </summary>
    public static IServiceCollection AddKoreNetKsscp(this IServiceCollection services)
    {
        var connection = Environment.GetEnvironmentVariable("KSSCP_SQL_WRITER_CONNECTION_STRING");
        var tenant = Environment.GetEnvironmentVariable("KSSCP_SQL_TENANT_ID");
        if (string.IsNullOrWhiteSpace(connection) || !Guid.TryParse(tenant, out var tenantId) || tenantId == Guid.Empty)
            throw new InvalidOperationException("KSSCP production requires a dedicated MSSQL registry writer and tenant.");
        return services.AddKoreNetKsscp(new Persistence.MssqlKsscpRegistryFactory(connection, tenantId));
    }

    /// <summary>
    /// Registers KSSCP with a chosen registry backing store — e.g.
    /// <c>new JsonFileKsscpRegistryFactory(dir)</c> for node-local durability or
    /// <c>new PostgresKsscpRegistryFactory(connStr)</c> for fleet persistence.
    /// </summary>
    public static IServiceCollection AddKoreNetKsscp(
        this IServiceCollection services, Persistence.IKsscpRegistryFactory registryFactory)
    {
        services.AddSingleton(registryFactory);
        services.AddSingleton(sp => new KsscpRegistries(
            sp.GetRequiredService<IKsscpEventSink>(), registryFactory));
        services.AddSingleton<ISovereignNonOverridePolicy, SovereignNonOverridePolicy>();
        services.AddSingleton<IPeopleInterestSafeguard, PeopleInterestSafeguard>();
        services.AddSingleton<IKoreNationConstitutionalGuardrail, KoreNationConstitutionalGuardrail>();
        services.AddSingleton<IMultiPartyTrustedDelegateFramework, MultiPartyTrustedDelegateFramework>();
        services.AddSingleton<IStakeholderInterestService, StakeholderInterestService>();
        services.AddSingleton<IKoreQuantumHandshake, KoreQuantumHandshake>();
        services.AddSingleton<IKoreTrustAnchor>(sp =>
            new KoreTrustAnchor(sp.GetRequiredService<KsscpRegistries>(),
                sp.GetRequiredService<IKsscpEventSink>()));
        services.AddSingleton<ICrossTenantTrustFabric, CrossTenantTrustFabric>();
        services.AddSingleton<IKoreSecurityAbstractionLayer, KoreSecurityAbstractionLayer>();
        services.AddSingleton<IWhitelistAutomationService, WhitelistAutomationService>();
        services.AddSingleton<INodeCapabilityDiscovery, NodeCapabilityDiscovery>();
        services.AddSingleton<IBankNodeBootstrap, BankNodeBootstrap>();
        services.AddSingleton<IMonetaryLayerRouter, MonetaryLayerRouter>();
        services.AddSingleton<IDeliveryEvidenceService, DeliveryEvidenceService>();
        services.AddSingleton<IInstitutionalChannelAuthorizer, InstitutionalChannelAuthorizer>();
        services.AddSingleton<IFinalityEvidenceGraph, FinalityEvidenceGraph>();
        services.AddSingleton<IEvidenceContradictionDetector, EvidenceContradictionDetector>();
        services.AddSingleton<IFinalityConsensusEngine, FinalityConsensusEngine>();
        services.AddSingleton<ICanonicalTransactionIdentityService, CanonicalTransactionIdentityService>();
        services.AddSingleton<IMultiPathReconciliationEngine, MultiPathReconciliationEngine>();
        services.AddSingleton<IFinalityCertificateService, FinalityCertificateService>();
        services.AddSingleton<ITruthFeedService, TruthFeedService>();
        services.AddSingleton<IKsscpCommandCenter, KsscpCommandCenterService>();
        services.AddSingleton<SourceFundsProofService>();
        services.AddSingleton<LedgerTruthService>();
        services.AddSingleton<BeneficiaryCreditProofService>();
        services.AddSingleton<SettlementTruthService>();
        services.AddSingleton<NostroTruthService>();
        services.AddSingleton<SuspenseLedgerService>();
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<SourceFundsProofService>());
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<LedgerTruthService>());
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<BeneficiaryCreditProofService>());
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<SettlementTruthService>());
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<NostroTruthService>());
        services.AddSingleton<TruthAdapterBase>(sp => sp.GetRequiredService<SuspenseLedgerService>());
        services.AddSingleton(sp => new FeedSweepOrchestrator(
            FeedBindingCatalog.Load(
                Environment.GetEnvironmentVariable("KSSCP_FEEDS_CONFIG")),
            sp.GetRequiredService<ITruthFeedService>(),
            sp.GetServices<TruthAdapterBase>()));
        return services;
    }
}
