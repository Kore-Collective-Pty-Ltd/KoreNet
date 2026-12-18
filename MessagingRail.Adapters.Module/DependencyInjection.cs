using MessagingRail.Adapters.Module.Abstractions;
using MessagingRail.Adapters.Module.Adapters;
using MessagingRail.Adapters.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace MessagingRail.Adapters.Module;

public static class DependencyInjection
{
    /// <summary>
    /// Every messaging rail adapter, paired with the settings that must be present for
    /// it to be constructible. Each adapter's constructor throws when its gateway URL is
    /// absent, and one unconfigured adapter breaks resolution of the whole
    /// IEnumerable&lt;IMessagingRailAdapter&gt;, so registration is gated on configuration.
    /// </summary>
    private static readonly (string ConfigKey, string EnvVar, Type AdapterType)[] AdapterSettings =
    {
        ("MessagingRails:ACH:GatewayUrl",            "ACH_GATEWAY_URL",            typeof(ACHAdapter)),
        ("MessagingRails:AKOPAY:GatewayUrl",         "AKOPAY_GATEWAY_URL",         typeof(AkoPayAdapter)),
        ("MessagingRails:ACSS:GatewayUrl",           "ACSS_GATEWAY_URL",           typeof(AcssAdapter)),
        ("MessagingRails:BACS:GatewayUrl",           "BACS_GATEWAY_URL",           typeof(BacsAdapter)),
        ("MessagingRails:BNB_BSC:GatewayUrl",        "BNB_BSC_GATEWAY_URL",        typeof(BnbBscAdapter)),
        ("MessagingRails:BTC_ONCHAIN:GatewayUrl",    "BTC_ONCHAIN_GATEWAY_URL",    typeof(BtcOnchainAdapter)),
        ("MessagingRails:CardSettlement:GatewayUrl", "CARD_SETTLEMENT_GATEWAY_URL", typeof(CardSettlementAdapter)),
        ("MessagingRails:CHAPS:GatewayUrl",          "CHAPS_GATEWAY_URL",          typeof(CHAPSAdapter)),
        ("MessagingRails:CHIPS:GatewayUrl",          "CHIPS_GATEWAY_URL",          typeof(ChipsAdapter)),
        ("MessagingRails:DEBICHECK:GatewayUrl",      "DEBICHECK_GATEWAY_URL",      typeof(DebiCheckAdapter)),
        ("MessagingRails:ETH_ONCHAIN:GatewayUrl",    "ETH_ONCHAIN_GATEWAY_URL",    typeof(EthOnchainAdapter)),
        ("MessagingRails:FEDNOW:GatewayUrl",         "FEDNOW_GATEWAY_URL",         typeof(FedNowAdapter)),
        ("MessagingRails:Fedwire:GatewayUrl",        "FEDWIRE_GATEWAY_URL",        typeof(FedwireAdapter)),
        ("MessagingRails:FIX:GatewayUrl",            "FIX_GATEWAY_URL",            typeof(FIXAdapter)),
        ("MessagingRails:FpML:GatewayUrl",           "FPML_GATEWAY_URL",           typeof(FpMLAdapter)),
        ("MessagingRails:FPS:GatewayUrl",            "FPS_GATEWAY_URL",            typeof(FpsAdapter)),
        ("MessagingRails:INTERAC:GatewayUrl",        "INTERAC_GATEWAY_URL",        typeof(InteracAdapter)),
        ("MessagingRails:IPP:GatewayUrl",            "IPP_GATEWAY_URL",            typeof(IppAdapter)),
        ("MessagingRails:LYNX:GatewayUrl",           "LYNX_GATEWAY_URL",           typeof(LynxAdapter)),
        ("MessagingRails:OMNIBRIDGE:GatewayUrl",     "OMNIBRIDGE_GATEWAY_URL",     typeof(OmnibridgeAdapter)),
        ("MessagingRails:OPEN_BANKING_PSD2:GatewayUrl", "OPEN_BANKING_PSD2_GATEWAY_URL", typeof(OpenBankingPsd2Adapter)),
        ("MessagingRails:OPEN_BANKING_SA:GatewayUrl", "OPEN_BANKING_SA_GATEWAY_URL", typeof(OpenBankingSaAdapter)),
        ("MessagingRails:PASA:GatewayUrl",           "PASA_GATEWAY_URL",           typeof(PASAAdapter)),
        ("MessagingRails:PayShap:GatewayUrl",        "PAYSHAP_GATEWAY_URL",        typeof(PayShapAdapter)),
        ("MessagingRails:RTGS:GatewayUrl",           "RTGS_GATEWAY_URL",           typeof(RTGSAdapter)),
        ("MessagingRails:RTC:GatewayUrl",            "RTC_GATEWAY_URL",            typeof(RtcAdapter)),
        ("MessagingRails:SEPA:GatewayUrl",           "SEPA_GATEWAY_URL",           typeof(SEPAAdapter)),
        ("MessagingRails:SEPA_INST:GatewayUrl",      "SEPA_INST_GATEWAY_URL",      typeof(SepaInstAdapter)),
        ("MessagingRails:SOL_ONCHAIN:GatewayUrl",    "SOL_ONCHAIN_GATEWAY_URL",    typeof(SolOnchainAdapter)),
        ("MessagingRails:SWIFT:GatewayUrl",          "SWIFT_GATEWAY_URL",          typeof(SwiftAdapter)),
        ("MessagingRails:TARGET2:GatewayUrl",        "TARGET2_GATEWAY_URL",        typeof(Target2Adapter)),
        ("MessagingRails:UAEFTS:GatewayUrl",         "UAEFTS_GATEWAY_URL",         typeof(UaeftsAdapter)),
        ("MessagingRails:USDC_ERC20:GatewayUrl",     "USDC_ERC20_GATEWAY_URL",     typeof(UsdcErc20Adapter)),
        ("MessagingRails:USDT_ERC20:GatewayUrl",     "USDT_ERC20_GATEWAY_URL",     typeof(UsdtErc20Adapter)),
        ("MessagingRails:USDT_TRC20:GatewayUrl",     "USDT_TRC20_GATEWAY_URL",     typeof(UsdtTrc20Adapter)),
    };

    public static IServiceCollection AddMessagingRailAdapters(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        ArgumentNullException.ThrowIfNull(configuration);

        // Shared adapter dependencies — previously unregistered, so any configured
        // adapter failed IEnumerable<IMessagingRailAdapter> resolution at first use.
        // LickSigner reads LICK:HmacKey (helm injects LICK__HmacKey); the optional
        // IKoreEventHubPublisher is resolved only if the host registered one.
        services.TryAddScoped<Common.Fabric.Security.ILickSigner>(sp =>
            new Common.Fabric.Security.LickSigner(
                sp.GetRequiredService<IConfiguration>(),
                sp.GetService<Common.Fabric.Messaging.IKoreEventHubPublisher>()));
        if (!string.IsNullOrWhiteSpace(configuration.GetConnectionString("FabricSqlDb")
                ?? configuration.GetConnectionString("FabricDb")))
        {
            services.TryAddScoped<Common.Fabric.Audit.IAuditPersistence, Common.Fabric.Audit.SqlAuditPersistence>();
        }
        services.TryAddScoped<Common.Fabric.Audit.IAuditTrail>(sp =>
            new Common.Fabric.Audit.AuditTrail(
                sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<Common.Fabric.Audit.AuditTrail>>(),
                sp.GetService<Common.Fabric.Audit.IAuditPersistence>()));

        foreach (var (configKey, envVar, adapterType) in AdapterSettings)
        {
            AddAdapterIfConfigured(services, configuration, configKey, envVar, adapterType);
        }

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

    private static void AddAdapterIfConfigured(
        IServiceCollection services,
        IConfiguration configuration,
        string configKey,
        string envVar,
        Type adapterType)
    {
        if (!IsConfigured(configuration, configKey, envVar))
        {
            return;
        }

        services.AddHttpClient(adapterType.Name);
        services.AddScoped(adapterType, sp =>
        {
            var http = sp.GetRequiredService<IHttpClientFactory>().CreateClient(adapterType.Name);
            return ActivatorUtilities.CreateInstance(sp, adapterType, http);
        });
        services.AddScoped(typeof(IMessagingRailAdapter), sp =>
            (IMessagingRailAdapter)sp.GetRequiredService(adapterType));
    }

    private static bool IsConfigured(IConfiguration configuration, string configKey, string envVar)
        => !string.IsNullOrWhiteSpace(configuration[configKey])
           || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(envVar));
}
