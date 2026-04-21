
namespace KoreNet.CrossIntegration;

/// <summary>
/// DI registration for all financial data provider UETR search services
/// </summary>
public static class FinancialProviderUetrSearchRegistration
{
    public static IServiceCollection AddFinancialProviderUetrSearchServices(this IServiceCollection services)
    {
        services.AddScoped<FinancialDataProviders.Module.Services.IMoodysUetrSearchService, FinancialDataProviders.Module.Services.MoodysUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IFitchUetrSearchService, FinancialDataProviders.Module.Services.FitchUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IStandardAndPoorsUetrSearchService, FinancialDataProviders.Module.Services.StandardAndPoorsUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IBloombergUetrSearchService, FinancialDataProviders.Module.Services.BloombergUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IEuroclearUetrSearchService, FinancialDataProviders.Module.Services.EuroclearUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IClearstreamUetrSearchService, FinancialDataProviders.Module.Services.ClearstreamUetrSearchService>();
        services.AddScoped<FinancialDataProviders.Module.Services.IGPITrackerUetrSearchService, FinancialDataProviders.Module.Services.GPITrackerUetrSearchService>();
        return services;
    }
}
