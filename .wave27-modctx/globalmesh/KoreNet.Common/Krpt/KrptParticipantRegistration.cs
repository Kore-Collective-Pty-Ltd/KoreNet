using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.Common.Krpt;

public static class KrptParticipantRegistration
{
    /// <summary>
    /// Registers a handler for every concrete PARTICIPANT trigger by discovery, so a handler added
    /// to the assembly cannot be left unwired.
    /// </summary>
    public static IServiceCollection AddKrptParticipantTriggers(this IServiceCollection services)
    {
        ArgumentNullException.ThrowIfNull(services);
        foreach (var type in ParticipantHandlerTypes())
        {
            services.AddTransient(typeof(IKrptTriggerHandler), type);
        }

        return services;
    }

    public static IEnumerable<Type> ParticipantHandlerTypes() =>
        typeof(KrptParticipantHandlerBase).Assembly.GetTypes()
            .Where(type => !type.IsAbstract && typeof(KrptParticipantHandlerBase).IsAssignableFrom(type))
            .OrderBy(type => type.Name, StringComparer.Ordinal);
}
