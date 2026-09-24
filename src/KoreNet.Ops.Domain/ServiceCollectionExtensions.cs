namespace KoreNet.Ops.Domain;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddKoreNetOpsDomain(this IServiceCollection services, IConfiguration configuration)
    {
        services.Configure<OrchestratorOptions>(configuration.GetSection(OrchestratorOptions.SectionName));
        services.Configure<ConnectorGovernanceOptions>(configuration.GetSection(ConnectorGovernanceOptions.SectionName));
        services.Configure<ConnectorCertificationOptions>(configuration.GetSection(ConnectorCertificationOptions.SectionName));
        services.Configure<ConnectorTelemetryScoreOptions>(configuration.GetSection(ConnectorTelemetryScoreOptions.SectionName));
        services.Configure<CorridorThresholdOptions>(configuration.GetSection(CorridorThresholdOptions.SectionName));
        services.Configure<ScorecardWeights>(configuration.GetSection(ScorecardWeights.SectionName));

        services.AddHttpClient<IKoreOrchestratorClient, KoreOrchestratorClient>();
        services.AddSingleton<IConnectorTelemetryStore>(sp =>
        {
            var connStr = configuration.GetConnectionString("TelemetryDb")
                ?? Environment.GetEnvironmentVariable("TELEMETRY_DB_CONNECTION_STRING")
                ?? throw new InvalidOperationException(
                    "[PRODUCTION ENFORCEMENT] TelemetryDb connection string is required. No InMemory fallback allowed.");
            return new PostgresConnectorTelemetryStore(connStr);
        });
        services.AddTransient<IConnectorCertificationGate, ConnectorCertificationGate>();
        services.AddTransient<IConnectorScorecardEngine, ConnectorScorecardEngine>();
        services.AddTransient<IRollingSlaEngine, RollingSlaEngine>();
        services.AddTransient<IPostingEvidenceEvaluator, PostingEvidenceEvaluator>();
        services.AddTransient<ConnectorGovernanceService>();

        var vaultUri = configuration["Azure:VaultUri"] ?? "https://koreconfigsa.vault.azure.net";
        services.AddSingleton<IKeyVaultSecretProvider>(sp =>
            new KeyVaultSecretProvider(vaultUri, sp.GetRequiredService<Microsoft.Extensions.Logging.ILogger<KeyVaultSecretProvider>>()));

        return services;
    }
}
