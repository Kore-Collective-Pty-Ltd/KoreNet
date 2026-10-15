using CoreBanking.Connectors.Module.Abstractions;
using CoreBanking.Connectors.Module.Connectors;
using CoreBanking.Connectors.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace CoreBanking.Connectors.Module;

public static class DependencyInjection
{
    /// <summary>
    /// Every core banking connector, paired with the settings that must be present
    /// for it to be constructible. Each connector's constructor throws when its
    /// gateway URL is absent, so registration is gated on configuration.
    /// </summary>
    private static readonly (string ConfigKey, string EnvVar)[] ConnectorSettings =
    {
        ("CoreBanking:Avaloq:GatewayUrl",     "AVALOQ_GATEWAY_URL"),
        ("CoreBanking:Backbase:GatewayUrl",   "BACKBASE_GATEWAY_URL"),
        ("CoreBanking:Bantotal:GatewayUrl",   "BANTOTAL_GATEWAY_URL"),
        ("CoreBanking:FIS:GatewayUrl",        "FIS_GATEWAY_URL"),
        ("CoreBanking:Finacle:GatewayUrl",    "FINACLE_GATEWAY_URL"),
        ("CoreBanking:Finastra:GatewayUrl",   "FINASTRA_GATEWAY_URL"),
        ("CoreBanking:Fiserv:GatewayUrl",     "FISERV_GATEWAY_URL"),
        ("CoreBanking:Flexcube:GatewayUrl",   "FLEXCUBE_GATEWAY_URL"),
        ("CoreBanking:Hogan:GatewayUrl",      "HOGAN_GATEWAY_URL"),
        ("CoreBanking:Mambu:GatewayUrl",      "MAMBU_GATEWAY_URL"),
        ("CoreBanking:Nucleus:GatewayUrl",    "NUCLEUS_GATEWAY_URL"),
        ("CoreBanking:OFSS:GatewayUrl",       "OFSS_GATEWAY_URL"),
        ("CoreBanking:SAPBanking:GatewayUrl", "SAP_BANKING_GATEWAY_URL"),
        ("CoreBanking:Silverlake:GatewayUrl", "SILVERLAKE_GATEWAY_URL"),
        ("CoreBanking:TCSBaNCS:GatewayUrl",   "TCS_BANCS_GATEWAY_URL"),
        ("CoreBanking:Temenos:GatewayUrl",    "TEMENOS_GATEWAY_URL"),
    };

    public static IServiceCollection AddCoreBankingConnectors(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        AddConnectorIfConfigured<AvaloqConnector>(services, configuration, 0);
        AddConnectorIfConfigured<BackbaseConnector>(services, configuration, 1);
        AddConnectorIfConfigured<BantotalConnector>(services, configuration, 2);
        AddConnectorIfConfigured<FISConnector>(services, configuration, 3);
        AddConnectorIfConfigured<FinacleConnector>(services, configuration, 4);
        AddConnectorIfConfigured<FinastraConnector>(services, configuration, 5);
        AddConnectorIfConfigured<FiservConnector>(services, configuration, 6);
        AddConnectorIfConfigured<FlexcubeConnector>(services, configuration, 7);
        AddConnectorIfConfigured<HoganConnector>(services, configuration, 8);
        AddConnectorIfConfigured<MambuConnector>(services, configuration, 9);
        AddConnectorIfConfigured<NucleusConnector>(services, configuration, 10);
        AddConnectorIfConfigured<OFSSConnector>(services, configuration, 11);
        AddConnectorIfConfigured<SAPBankingConnector>(services, configuration, 12);
        AddConnectorIfConfigured<SilverlakeConnector>(services, configuration, 13);
        AddConnectorIfConfigured<TCSBaNCSConnector>(services, configuration, 14);
        AddConnectorIfConfigured<TemenosConnector>(services, configuration, 15);

        services.AddScoped<IConnectorRegistryService, ConnectorRegistryService>();

        services.AddHttpClient(nameof(ConnectorObApiGatewayService))
            .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler
            {
                AllowAutoRedirect = false,
                UseCookies = false,
            });
        services.AddScoped<IConnectorObApiGatewayService, ConnectorObApiGatewayService>();

        return services;
    }

    /// <summary>
    /// Reports which connectors are configured, so callers can surface the reachable
    /// estate instead of inferring it from a registry that silently omits the rest.
    /// </summary>
    public static IReadOnlyList<string> GetConfiguredConnectorSettings(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        return ConnectorSettings
            .Where(s => IsConfigured(configuration, s.ConfigKey, s.EnvVar))
            .Select(s => s.ConfigKey)
            .ToList();
    }

    private static void AddConnectorIfConfigured<TConnector>(
        IServiceCollection services,
        IConfiguration configuration,
        int settingsIndex)
        where TConnector : class, ICoreBankingConnector
    {
        var (configKey, envVar) = ConnectorSettings[settingsIndex];
        if (!IsConfigured(configuration, configKey, envVar))
        {
            return;
        }

        services.AddHttpClient<TConnector>()
            .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler
            {
                AllowAutoRedirect = false,
                UseCookies = false,
            });
        services.AddScoped<ICoreBankingConnector>(sp => sp.GetRequiredService<TConnector>());
    }

    private static bool IsConfigured(IConfiguration configuration, string configKey, string envVar)
        => IsReal(configuration[configKey])
           || IsReal(Environment.GetEnvironmentVariable(envVar));

    // An unresolved substitution placeholder (${VAR} or #{VAR}#) is not a real
    // gateway URL — registering a connector against it only manufactures an
    // unhealthy component that no upstream can ever satisfy.
    private static bool IsReal(string? value)
        => !string.IsNullOrWhiteSpace(value)
           && !(value.StartsWith("${", StringComparison.Ordinal) && value.EndsWith('}'))
           && !(value.StartsWith("#{", StringComparison.Ordinal) && value.EndsWith("}#"));
}
