using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric.Finality;

public static class PaymentFinalityServiceCollectionExtensions
{
    public static IServiceCollection AddPaymentFinalityVectorClient(this IServiceCollection services, IConfiguration configuration)
    {
        var baseUrl = configuration[PaymentFinalityVectorClient.ConfigurationKey] ?? PaymentFinalityVectorClient.DefaultBaseUrl;
        services.AddHttpClient<IPaymentFinalityVectorClient, PaymentFinalityVectorClient>(c =>
        {
            c.BaseAddress = new Uri(baseUrl.TrimEnd('/') + "/");
            c.Timeout = TimeSpan.FromSeconds(10);
        });
        return services;
    }

    /// <summary>
    /// Ledger Finality Mesh for nostro/FFC routes: evaluation, Sentinel cases, ULL outcome records
    /// and query-before-retry. Requires an <see cref="Messaging.IMessageBus"/> registration and the
    /// PCF vector client (<see cref="AddPaymentFinalityVectorClient"/>).
    /// </summary>
    public static IServiceCollection AddNostroFfcLedgerFinality(this IServiceCollection services)
    {
        services.AddSingleton<NostroFfc.ISentinelFinalityCaseSink, NostroFfc.MessageBusSentinelFinalityCaseSink>();
        services.AddSingleton<NostroFfc.IUllFinalityOutcomeWriter, NostroFfc.MessageBusUllFinalityOutcomeWriter>();
        services.AddTransient<NostroFfc.IPaymentInstructionStatusQuery, NostroFfc.PcfInstructionStatusQuery>();
        services.AddTransient<NostroFfc.QueryBeforeRetryGuard>();
        services.AddSingleton<NostroFfc.LedgerFinalityMesh>();
        return services;
    }
}
