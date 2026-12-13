using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.EntityFrameworkCore;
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
        services.AddScoped<IM365ApprovalService, M365ApprovalService>();
        services.AddScoped<IAuditWriter, AuditWriter>();
        services.AddScoped<IEscalationPackService, EscalationPackService>();

        // Register hosted service for Service Bus event processing
        services.AddHostedService<TeamsIntegrationHostedService>();

        return services;
    }

    private static void AddApprovalPersistence(IServiceCollection services, IConfiguration configuration)
    {
        services.AddDbContext<TeamsApprovalDbContext>(options => ConfigureApprovalDatabase(options, configuration));
        // The nonce store must match the approval database dialect: SQL Server uses
        // UPDLOCK/HOLDLOCK + SYSUTCDATETIME(), PostgreSQL uses ON CONFLICT + now().
        var connection = ApprovalConnectionString(configuration);
        if (!string.IsNullOrWhiteSpace(connection)
            && !connection.StartsWith("${", StringComparison.Ordinal)
            && !connection.StartsWith("#{", StringComparison.Ordinal)
            && TeamsApprovalDatabaseTarget.IsSqlServerFormat(connection))
        {
            services.AddSingleton<ITeamsCardNonceStore, SqlCardNonceStore>();
        }
        AddApprovalNotifications(services, ApprovalPersistenceIsConfigured(configuration), configuration);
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
        => configuration.GetConnectionString("FabricSqlDb")
            ?? configuration.GetConnectionString("FabricDb")
            ?? configuration["FABRIC_DB_CONNECTION_STRING"]
            ?? configuration["AZURE_SQL_CONNECTION_STRING"];

    // The notification sink accepts EITHER a Service Bus connection string OR a
    // namespace FQDN (see TeamsApprovalNotificationSink ctor); the Teams webhook is
    // optional — SendTeamsAsync no-ops when it is absent. Registering the
    // sink/dispatcher/worker only when a bus transport is configured keeps
    // TeamsApprovalOutboxWorker from throwing InvalidOperationException every cycle
    // while still letting the outbox drain wherever Service Bus is reachable.
    internal static bool ApprovalNotificationSinkIsConfigured(IConfiguration configuration)
    {
        var connectionString = FirstConfiguredValue(configuration,
            "Teams:ApprovalNotifications:ConnectionString",
            "MessageBus:ServiceBusConnectionString",
            "SERVICEBUS_CONNECTION_STRING",
            "AZURE_SERVICEBUS_CONNECTION_STRING",
            "SERVICE_BUS_CONNECTION_STRING");
        var namespaceFqdn = FirstConfiguredValue(configuration,
            "Teams:ApprovalNotifications:ServiceBusNamespace",
            "SERVICE_BUS_NAMESPACE_FQDN",
            "MessageBus:NamespaceFqdn",
            "MessageBus:Namespace");
        return !string.IsNullOrWhiteSpace(connectionString) || !string.IsNullOrWhiteSpace(namespaceFqdn);
    }

    private static string? FirstConfiguredValue(IConfiguration configuration, params string[] keys)
    {
        foreach (var key in keys)
        {
            var value = configuration[key];
            if (!string.IsNullOrWhiteSpace(value) && !IsUnresolvedPlaceholder(value))
                return value;
        }

        return null;
    }

    private static bool IsUnresolvedPlaceholder(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
        {
            return false;
        }

        var trimmed = value.Trim();
        return trimmed.StartsWith("${", StringComparison.Ordinal)
            || trimmed.StartsWith("#{", StringComparison.Ordinal);
    }

    private static void AddApprovalNotifications(IServiceCollection services, bool persistenceConfigured, IConfiguration? configuration)
    {
        services.TryAddSingleton<ITeamsCardNonceStore, SqlCardNonceStore>();
        if (configuration is not null && ApprovalNotificationSinkIsConfigured(configuration))
        {
            services.AddHttpClient("TeamsApprovalNotifications", client => client.Timeout = TimeSpan.FromSeconds(10))
                .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });
            services.AddSingleton<ITeamsApprovalNotificationSink, TeamsApprovalNotificationSink>();
            services.AddScoped<TeamsApprovalOutboxDispatcher>();
            services.AddHostedService<TeamsApprovalOutboxWorker>();
        }
        if (persistenceConfigured)
            services.AddHealthChecks().AddCheck<TeamsApprovalPersistenceHealthCheck>("teams-approval-persistence", tags: new[] { "ready" });
    }

    private static void ConfigureApprovalDatabase(DbContextOptionsBuilder options, IConfiguration configuration)
    {
        var connection = ApprovalConnectionString(configuration);
        if (string.IsNullOrWhiteSpace(connection) || connection.StartsWith("${") || connection.StartsWith("#{"))
            throw new InvalidOperationException("Teams approval persistence requires a configured FabricDb connection");
        TeamsApprovalDatabaseTarget.Validate(connection, configuration["Teams:ApprovalPersistence:ExpectedDatabase"]);
        options.UseSqlServer(connection);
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
        // Approval notifications stay off: the sink cannot prove a webhook exists here.
        AddApprovalNotifications(services, persistenceConfigured: true, configuration: null);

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
        services.AddScoped<IM365ApprovalService, M365ApprovalService>();
        services.AddScoped<IAuditWriter, AuditWriter>();
        services.AddScoped<IEscalationPackService, EscalationPackService>();

        // Register hosted service for Service Bus event processing
        services.AddHostedService<TeamsIntegrationHostedService>();

        return services;
    }
}
