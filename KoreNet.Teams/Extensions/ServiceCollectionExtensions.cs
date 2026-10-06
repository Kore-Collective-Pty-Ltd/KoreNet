using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.EntityFrameworkCore;
using KoreNet.Teams.Services;
using KoreNet.Common.Persistence;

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

        AddApprovalPersistence(services, configuration);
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

    private static void AddApprovalPersistence(IServiceCollection services, IConfiguration configuration)
    {
        services.AddDbContext<TeamsApprovalDbContext>(options => ConfigureApprovalDatabase(options, configuration));
        AddApprovalNotifications(services, ApprovalPersistenceIsConfigured(configuration));
        if (ApprovalNotificationSinkIsConfigured(configuration))
        {
            services.AddScoped<ITeamsApprovalNotificationSink, TeamsApprovalNotificationSink>();
            services.AddScoped<TeamsApprovalOutboxDispatcher>();
            services.AddHostedService<TeamsApprovalOutboxWorker>();
        }
    }

    // Registration is the switch: approval persistence that was never configured must not gate
    // readiness for the whole service, while a configured-but-invalid one still must.
    internal static bool ApprovalPersistenceIsConfigured(IConfiguration configuration)
    {
        var connection = ApprovalConnectionString(configuration);
        return !string.IsNullOrWhiteSpace(connection)
            && !connection.StartsWith("${", StringComparison.Ordinal)
            && !connection.StartsWith("#{", StringComparison.Ordinal)
            && !string.IsNullOrWhiteSpace(configuration["Teams:ApprovalPersistence:ExpectedDatabase"]);
    }

    private static string? ApprovalConnectionString(IConfiguration configuration)
        => configuration.GetConnectionString("FabricDb")
            ?? configuration.GetConnectionString("FabricSqlDb")
            ?? configuration["KORENET_SQL_CONNECTION_STRING"]
            ?? configuration["AZURE_SQL_CONNECTION_STRING"]
            ?? configuration["FABRIC_DB_CONNECTION_STRING"]
            ?? configuration["AZURE_POSTGRESQL_CONNECTION_STRING"];

    private static void AddApprovalNotifications(IServiceCollection services, bool persistenceConfigured)
    {
        services.AddSingleton<ITeamsCardNonceStore, PostgresCardNonceStore>();
        services.AddHttpClient("TeamsApprovalNotifications", client => client.Timeout = TimeSpan.FromSeconds(10))
            .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });
        if (persistenceConfigured)
            services.AddHealthChecks().AddCheck<TeamsApprovalPersistenceHealthCheck>("teams-approval-persistence", tags: new[] { "ready" });
    }

    /// <summary>
    /// Registers the outbox dispatcher + worker only when a notification sink is
    /// fully configured (Service Bus namespace FQDN AND an HTTPS Teams webhook).
    /// Registered-but-unconfigured crashed the worker loop every poll with
    /// InvalidOperationException from the sink constructor. With no sink the
    /// entries stay pending in teams.teams_approval_outbox — fail-closed, they
    /// dispatch once the sink is configured.
    /// </summary>
    internal static bool ApprovalNotificationSinkIsConfigured(IConfiguration configuration)
    {
        var ns = configuration["Teams:ApprovalNotifications:ServiceBusNamespace"]
            ?? configuration["SERVICE_BUS_NAMESPACE_FQDN"];
        var webhook = configuration["Teams:ApprovalNotifications:WebhookUrl"]
            ?? configuration["TEAMS_WEBHOOK_URL"];
        return !string.IsNullOrWhiteSpace(ns)
            && Uri.TryCreate(webhook, UriKind.Absolute, out var uri)
            && uri.Scheme == Uri.UriSchemeHttps;
    }

    private static void ConfigureApprovalDatabase(DbContextOptionsBuilder options, IConfiguration configuration)
    {
        var connection = ApprovalConnectionString(configuration);
        if (string.IsNullOrWhiteSpace(connection) || connection.StartsWith("${") || connection.StartsWith("#{"))
            throw new InvalidOperationException("Teams approval persistence requires a configured FabricDb PostgreSQL connection");
        TeamsApprovalDatabaseTarget.Validate(connection, configuration["Teams:ApprovalPersistence:ExpectedDatabase"]);
        options.UseKoreDb(connection, configuration);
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
        services.AddDbContext<TeamsApprovalDbContext>((provider, options) =>
            ConfigureApprovalDatabase(options, provider.GetRequiredService<IConfiguration>()));
        // This overload carries no configuration to inspect, so keep the stricter gate.
        AddApprovalNotifications(services, persistenceConfigured: true);
        services.AddScoped<ITeamsApprovalNotificationSink, TeamsApprovalNotificationSink>();
        services.AddScoped<TeamsApprovalOutboxDispatcher>();
        services.AddHostedService<TeamsApprovalOutboxWorker>();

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
