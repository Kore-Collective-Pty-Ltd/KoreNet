using Microsoft.Extensions.DependencyInjection;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;

namespace KoreNet.Ledger.Core.Extensions;

/// <summary>
/// Extension methods for registering Ledger Core services with dependency injection.
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds all Ledger Core services to the service collection.
    /// </summary>
    public static IServiceCollection AddLedgerCore(this IServiceCollection services)
    {
        services.AddScoped<IPromotionEngine, PromotionEngine>();
        services.AddScoped<ICapitalImpactEngine, CapitalImpactEngine>();
        services.AddScoped<ISentinelService, SentinelService>();
        services.AddScoped<ILiquidityFacilityService, LiquidityFacilityService>();
        services.AddScoped<IAuditHashChainService, AuditHashChainService>();
        services.AddScoped<IIdentityMandateService, IdentityMandateService>();
        
        return services;
    }
    
    /// <summary>
    /// Adds the Promotion Engine service.
    /// </summary>
    public static IServiceCollection AddPromotionEngine(this IServiceCollection services)
    {
        services.AddScoped<IPromotionEngine, PromotionEngine>();
        return services;
    }
    
    /// <summary>
    /// Adds the Capital Impact Engine service.
    /// </summary>
    public static IServiceCollection AddCapitalImpactEngine(this IServiceCollection services)
    {
        services.AddScoped<ICapitalImpactEngine, CapitalImpactEngine>();
        return services;
    }
    
    /// <summary>
    /// Adds the Sentinel SIEM service.
    /// </summary>
    public static IServiceCollection AddSentinelService(this IServiceCollection services)
    {
        services.AddScoped<ISentinelService, SentinelService>();
        return services;
    }
    
    /// <summary>
    /// Adds the Liquidity Facility service.
    /// </summary>
    public static IServiceCollection AddLiquidityFacilityService(this IServiceCollection services)
    {
        services.AddScoped<ILiquidityFacilityService, LiquidityFacilityService>();
        return services;
    }
    
    /// <summary>
    /// Adds the Audit Hash Chain service.
    /// </summary>
    public static IServiceCollection AddAuditHashChainService(this IServiceCollection services)
    {
        services.AddScoped<IAuditHashChainService, AuditHashChainService>();
        return services;
    }
    
    /// <summary>
    /// Adds the Identity and Mandate service.
    /// </summary>
    public static IServiceCollection AddIdentityMandateService(this IServiceCollection services)
    {
        services.AddScoped<IIdentityMandateService, IdentityMandateService>();
        return services;
    }
}
