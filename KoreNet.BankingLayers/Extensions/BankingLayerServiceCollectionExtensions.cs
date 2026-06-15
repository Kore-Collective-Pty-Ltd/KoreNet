using KoreNet.BankingLayers.Layers;
using KoreNet.Governance.Contracts;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.BankingLayers.Extensions;

/// <summary>
/// DI registration for all 12 mandatory banking layers.
/// </summary>
public static class BankingLayerServiceCollectionExtensions
{
    public static IServiceCollection AddBankingLayers(this IServiceCollection services)
    {
        services.AddSingleton<IBankingLayer, LiquidityLayer>();
        services.AddSingleton<IBankingLayer, CapitalAdequacyLayer>();
        services.AddSingleton<IBankingLayer, CounterpartyExposureLayer>();
        services.AddSingleton<IBankingLayer, CorridorEligibilityLayer>();
        services.AddSingleton<IBankingLayer, ComplianceSanctionsLayer>();
        services.AddSingleton<IBankingLayer, CreditLinesLayer>();
        services.AddSingleton<IBankingLayer, SettlementRiskLayer>();
        services.AddSingleton<IBankingLayer, LiquidityCoverageRatioLayer>();
        services.AddSingleton<IBankingLayer, SystemicExposureLayer>();
        services.AddSingleton<IBankingLayer, ReserveIntegrityLayer>();
        services.AddSingleton<IBankingLayer, TreasuryPolicyLayer>();
        services.AddSingleton<IBankingLayer, FinalSettlementIntegrityLayer>();

        return services;
    }
}
