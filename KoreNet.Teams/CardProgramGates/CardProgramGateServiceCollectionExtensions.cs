using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;

namespace KoreNet.Teams.CardProgramGates;

public static class CardProgramGateServiceCollectionExtensions
{
    /// <summary>
    /// Registers the KoreOne BIN go-live and card-activation approval gates.
    /// Evidence comes from the evidence register; production-route, processor
    /// and lifecycle adapters default to fail-closed implementations. Register
    /// real adapters before this call (TryAdd keeps them).
    /// </summary>
    public static IServiceCollection AddCardProgramApprovalGates(this IServiceCollection services,
        IConfiguration configuration)
    {
        services.Configure<CardProgramGateOptions>(configuration.GetSection(CardProgramGateOptions.SectionName));
        services.TryAddScoped<ICardProgramEvidenceProvider, DbCardProgramEvidenceProvider>();
        services.TryAddScoped<ICardProgramEvidenceRegister, CardProgramEvidenceRegister>();
        services.TryAddScoped<IBinProductionDeploymentRoute, UnconfiguredBinProductionDeploymentRoute>();
        services.TryAddScoped<ICardActivationProcessor, UnconfiguredCardActivationProcessor>();
        services.TryAddScoped<ICardLifecycleRegister, UnconfiguredCardLifecycleRegister>();
        services.TryAddScoped<ICardProgramGateStore, EfCardProgramGateStore>();
        services.TryAddScoped<ICardProgramApprovalGateService, CardProgramApprovalGateService>();
        services.AddHostedService<CardProgramGateMonitor>();
        return services;
    }
}
