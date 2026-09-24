using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 16 — Azure Managed Services Readiness.
/// Validates Azure managed services.
/// </summary>
public sealed class AzureInfrastructureValidator : IReadinessValidator
{
    private readonly ILogger<AzureInfrastructureValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.AzureInfrastructure;
    public int Order => 18;

    public AzureInfrastructureValidator(ILogger<AzureInfrastructureValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing Azure infrastructure readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>
        {
            DataBackedCheck.NotYetImplemented(
                "keyvault_reachable", "Azure/KeyVault",
                "Key Vault reachable", true),

            DataBackedCheck.NotYetImplemented(
                "required_secrets_present", "Azure/KeyVault/Secrets",
                "Required secrets present in Key Vault", true),

            DataBackedCheck.NotYetImplemented(
                "managed_identity_assignments_valid", "Azure/ManagedIdentity",
                "Managed Identity assignments valid", true),

            DataBackedCheck.NotYetImplemented(
                "service_bus_namespaces_reachable", "Azure/ServiceBus",
                "Service Bus namespaces reachable", true),

            DataBackedCheck.NotYetImplemented(
                "queues_topics_healthy", "Azure/ServiceBus/Queues",
                "Queues and topics healthy", true),

            DataBackedCheck.NotYetImplemented(
                "dlq_within_threshold", "Azure/ServiceBus/DLQ",
                "DLQ within threshold", true),

            DataBackedCheck.NotYetImplemented(
                "storage_account_reachable", "Azure/Storage",
                "Storage account reachable", false),

            DataBackedCheck.NotYetImplemented(
                "app_services_healthy", "Azure/AppServices",
                "App Services / Container Apps healthy", true),

            DataBackedCheck.NotYetImplemented(
                "api_management_reachable", "Azure/APIM",
                "API Management reachable", false),

            DataBackedCheck.NotYetImplemented(
                "application_insights_connected", "Azure/AppInsights",
                "Application Insights connected", true),

            DataBackedCheck.NotYetImplemented(
                "log_analytics_receiving", "Azure/LogAnalytics",
                "Log Analytics receiving logs", true),

            DataBackedCheck.NotYetImplemented(
                "private_networking_healthy", "Azure/Networking",
                "Private networking healthy if enabled", false)
        };

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Azure infrastructure readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
