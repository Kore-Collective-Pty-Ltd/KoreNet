using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptSagaRegistration
{
    public static IServiceCollection AddKrptSagaTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in SagaHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> SagaHandlerTypes() =>
        typeof(KrptSagaHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptSagaHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}