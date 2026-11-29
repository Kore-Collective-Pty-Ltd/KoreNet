using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptPaymentRegistration
{
    /// <summary>
    /// Registers a handler for every concrete PAYMENT trigger by discovery, so a handler added to
    /// the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptPaymentTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in PaymentHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> PaymentHandlerTypes() =>
        typeof(KrptPaymentHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptPaymentHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
