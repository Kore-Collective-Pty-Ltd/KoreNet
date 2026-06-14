using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Connectors;
using CoreBanking.Connectors.Module.Services;
using Microsoft.Extensions.DependencyInjection;

namespace CoreBanking.Connectors.Module;

public static class DependencyInjection
{
    public static IServiceCollection AddCoreBankingConnectors(this IServiceCollection services)
    {
        // Register all 8 core banking connectors
        services.AddHttpClient<FlexcubeConnector>();
        services.AddHttpClient<HoganConnector>();
        services.AddHttpClient<FinacleConnector>();
        services.AddHttpClient<TemenosConnector>();
        services.AddHttpClient<SAPBankingConnector>();
        services.AddHttpClient<MambuConnector>();
        services.AddHttpClient<FISConnector>();
        services.AddHttpClient<FiservConnector>();

        // Register as ICoreBankingConnector collection
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<FlexcubeConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<HoganConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<FinacleConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<TemenosConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<SAPBankingConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<MambuConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<FISConnector>());
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<FiservConnector>());

        // Register connector registry
        services.AddScoped<IConnectorRegistryService, ConnectorRegistryService>();

        services.AddHttpClient(nameof(ConnectorObApiGatewayService));
        services.AddScoped<IConnectorObApiGatewayService, ConnectorObApiGatewayService>();

        return services;
    }
}
