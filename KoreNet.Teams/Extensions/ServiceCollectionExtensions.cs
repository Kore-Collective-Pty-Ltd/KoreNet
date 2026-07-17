using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.Services;

namespace KoreNet.Teams.Extensions;

/// <summary>
/// Extension methods for registering Teams integration services.
/// </summary>
public static class ServiceCollectionExtensions
{
    /// <summary>
    /// Adds Teams integration services to the service collection.
    /// </summary>
    /// <param name="services">Service collection</param>
    /// <param name="configuration">Configuration</param>
    /// <returns>Service collection for chaining</returns>
    public static IServiceCollection AddTeamsIntegration(
        this IServiceCollection services,
        IConfiguration configuration)
    {
        // Register configuration options
        services.Configure<TeamsOptions>(configuration.GetSection(TeamsOptions.SectionName));
        services.Configure<TeamsRbacOptions>(configuration.GetSection(TeamsRbacOptions.SectionName));

        // Register HTTP clients
        services.AddHttpClient("GraphTeams", client =>
        {
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        services.AddHttpClient("LickService", client =>
        {
            var lickBaseUrl = configuration.GetValue<string>("Teams:Lick:BaseUrl") ?? "https://lick.korenet.cloud";
            client.BaseAddress = new Uri(lickBaseUrl);
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        // Register memory cache for nonce storage
        services.AddMemoryCache();

        // Register core services (singletons for stateless services)
        services.AddSingleton<ITeamsClient, GraphTeamsClient>();
        services.AddSingleton<ITeamsRoutingPolicy, TeamsRoutingPolicy>();
        services.AddSingleton<ITeamsMessageComposer, TeamsMessageComposer>();
        services.AddSingleton<ICardTokenSigner, CardTokenSigner>();
        services.AddSingleton<IRbacEvaluator, RbacEvaluator>();
        services.AddSingleton<IAdaptiveCardFactory, AdaptiveCardFactory>();
        services.AddSingleton<ICaseStateMachine, CaseStateMachine>();
        services.AddSingleton<ILickSignatureVerifier, LickSignatureVerifier>();
        services.AddSingleton<IAgentMemoryStore, AgentMemoryStore>();

        // Register stateful services (scoped for request-based state)
        services.AddScoped<ICaseService, CaseService>();
        services.AddScoped<IApprovalService, ApprovalService>();
        services.AddScoped<IAuditWriter, AuditWriter>();
        services.AddScoped<IEscalationPackService, EscalationPackService>();

        // Register hosted service for Service Bus event processing
        services.AddHostedService<TeamsIntegrationHostedService>();

        return services;
    }

    /// <summary>
    /// Adds Teams integration services with custom configuration action.
    /// </summary>
    /// <param name="services">Service collection</param>
    /// <param name="configureOptions">Configuration action</param>
    /// <returns>Service collection for chaining</returns>
    public static IServiceCollection AddTeamsIntegration(
        this IServiceCollection services,
        Action<TeamsOptions> configureOptions)
    {
        // Register configuration options
        services.Configure(configureOptions);
        services.Configure<TeamsRbacOptions>(_ => { });

        // Register HTTP clients
        services.AddHttpClient("GraphTeams", client =>
        {
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        services.AddHttpClient("LickService", client =>
        {
            client.DefaultRequestHeaders.Add("Accept", "application/json");
        });

        // Register memory cache for nonce storage
        services.AddMemoryCache();

        // Register core services (singletons for stateless services)
        services.AddSingleton<ITeamsClient, GraphTeamsClient>();
        services.AddSingleton<ITeamsRoutingPolicy, TeamsRoutingPolicy>();
        services.AddSingleton<ITeamsMessageComposer, TeamsMessageComposer>();
        services.AddSingleton<ICardTokenSigner, CardTokenSigner>();
        services.AddSingleton<IRbacEvaluator, RbacEvaluator>();
        services.AddSingleton<IAdaptiveCardFactory, AdaptiveCardFactory>();
        services.AddSingleton<ICaseStateMachine, CaseStateMachine>();
        services.AddSingleton<ILickSignatureVerifier, LickSignatureVerifier>();
        services.AddSingleton<IAgentMemoryStore, AgentMemoryStore>();

        // Register stateful services (scoped for request-based state)
        services.AddScoped<ICaseService, CaseService>();
        services.AddScoped<IApprovalService, ApprovalService>();
        services.AddScoped<IAuditWriter, AuditWriter>();
        services.AddScoped<IEscalationPackService, EscalationPackService>();

        // Register hosted service for Service Bus event processing
        services.AddHostedService<TeamsIntegrationHostedService>();

        return services;
    }
}
