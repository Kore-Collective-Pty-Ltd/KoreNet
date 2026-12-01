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
}
