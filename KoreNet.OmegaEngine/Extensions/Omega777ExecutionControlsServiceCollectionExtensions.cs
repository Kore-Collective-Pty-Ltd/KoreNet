using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.OmegaEngine.Extensions;

public static class Omega777ExecutionControlsServiceCollectionExtensions
{
    /// <summary>
    /// Registers the Omega777 final outbound execution boundary controls:
    /// instruction journal (in-memory or SQL when SqlConnectionFactory is set),
    /// sovereign mandate source and recovery posture options.
    /// </summary>
    public static IServiceCollection AddOmega777ExecutionControls(
        this IServiceCollection services,
        Action<KoreNet.OmegaEngine.Omega777.Omega777ExecutionControlsOptions> configure)
    {
        var options = new KoreNet.OmegaEngine.Omega777.Omega777ExecutionControlsOptions();
        configure(options);
        services.AddSingleton(options);

        services.AddSingleton<KoreNet.OmegaEngine.Omega777.IInstructionJournal>(sp =>
            options.Journal
            ?? (options.SqlConnectionFactory is { } factory
                ? new KoreNet.OmegaEngine.Omega777.SqlInstructionJournal(() => factory(sp))
                : new KoreNet.OmegaEngine.Omega777.InMemoryInstructionJournal()));

        services.AddSingleton<KoreNet.OmegaEngine.Omega777.IMandateSource>(
            options.MandateSource ?? new KoreNet.OmegaEngine.Omega777.UnconfiguredMandateSource());

        return services;
    }
}
