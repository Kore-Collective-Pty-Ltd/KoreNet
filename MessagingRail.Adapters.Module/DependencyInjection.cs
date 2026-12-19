using MessagingRail.Adapters.Module.Abstractions;
using MessagingRail.Adapters.Module.Adapters;
using MessagingRail.Adapters.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace MessagingRail.Adapters.Module;

public static class DependencyInjection
{
    /// <summary>
    /// Every messaging rail adapter, paired with the settings that must be present for
    /// it to be constructible. Each adapter's constructor throws when its gateway URL is
    /// absent, and one unconfigured adapter breaks resolution of the whole
    /// IEnumerable&lt;IMessagingRailAdapter&gt;, so registration is gated on configuration.
    /// </summary>
    private static readonly (string ConfigKey, string EnvVar)[] AdapterSettings =
    {
        ("MessagingRails:ACH:GatewayUrl",            "ACH_GATEWAY_URL"),
        ("MessagingRails:CHAPS:GatewayUrl",          "CHAPS_GATEWAY_URL"),
        ("MessagingRails:CardSettlement:GatewayUrl", "CARD_SETTLEMENT_GATEWAY_URL"),
        ("MessagingRails:FIX:GatewayUrl",            "FIX_GATEWAY_URL"),
        ("MessagingRails:Fedwire:GatewayUrl",        "FEDWIRE_GATEWAY_URL"),
        ("MessagingRails:FpML:GatewayUrl",           "FPML_GATEWAY_URL"),
        ("MessagingRails:PASA:GatewayUrl",           "PASA_GATEWAY_URL"),
        ("MessagingRails:PayShap:GatewayUrl",        "PAYSHAP_GATEWAY_URL"),
        ("MessagingRails:RTGS:GatewayUrl",           "RTGS_GATEWAY_URL"),
        ("MessagingRails:SEPA:GatewayUrl",           "SEPA_GATEWAY_URL"),
    };

    public static IServiceCollection AddMessagingRailAdapters(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        AddAdapterIfConfigured<ACHAdapter>(services, configuration, 0);
        AddAdapterIfConfigured<CHAPSAdapter>(services, configuration, 1);
        AddAdapterIfConfigured<CardSettlementAdapter>(services, configuration, 2);
        AddAdapterIfConfigured<FIXAdapter>(services, configuration, 3);
        AddAdapterIfConfigured<FedwireAdapter>(services, configuration, 4);
        AddAdapterIfConfigured<FpMLAdapter>(services, configuration, 5);
        AddAdapterIfConfigured<PASAAdapter>(services, configuration, 6);
        AddAdapterIfConfigured<PayShapAdapter>(services, configuration, 7);
        AddAdapterIfConfigured<RTGSAdapter>(services, configuration, 8);
        AddAdapterIfConfigured<SEPAAdapter>(services, configuration, 9);

        services.AddHttpClient(nameof(MessagingRailObApiGatewayService));
        services.AddScoped<IMessagingRailObApiGatewayService, MessagingRailObApiGatewayService>();

        return services;
    }

    /// <summary>
    /// Reports which rail gateways are configured, so callers can distinguish a rail that
    /// is genuinely unhealthy from one that was never wired up.
    /// </summary>
    public static IReadOnlyList<string> GetConfiguredRailSettings(IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        return AdapterSettings
            .Where(s => IsConfigured(configuration, s.ConfigKey, s.EnvVar))
            .Select(s => s.ConfigKey)
            .ToList();
    }

    private static void AddAdapterIfConfigured<TAdapter>(
        IServiceCollection services,
        IConfiguration configuration,
        int settingsIndex)
        where TAdapter : class, IMessagingRailAdapter
    {
        var (configKey, envVar) = AdapterSettings[settingsIndex];
        if (!IsConfigured(configuration, configKey, envVar))
        {
            return;
        }

        services.AddHttpClient<TAdapter>();
        services.AddScoped<IMessagingRailAdapter>(sp => sp.GetRequiredService<TAdapter>());
    }

    private static bool IsConfigured(IConfiguration configuration, string configKey, string envVar)
        => !string.IsNullOrWhiteSpace(configuration[configKey])
           || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(envVar));
}
