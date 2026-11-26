using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 17 — API Readiness.
/// Validates all required APIs.
/// </summary>
public sealed class ApiReadinessValidator : IReadinessValidator
{
    private readonly ILogger<ApiReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.ApiReadiness;
    public int Order => 15;

    private static readonly string[] RequiredApiGroups =
    {
        "onboarding", "signatories", "accounts", "account_numbers",
        "treasury", "vaults", "corridors", "correspondents",
        "toggles", "workflows", "audit", "readiness", "reconciliation"
    };

    public ApiReadinessValidator(ILogger<ApiReadinessValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing API readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>();

        foreach (var apiGroup in RequiredApiGroups)
        {
            var entity = $"API/{apiGroup}";

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"health_endpoint_ok_{apiGroup}", entity,
                $"Health endpoint OK for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"auth_pipeline_ok_{apiGroup}", entity,
                $"Auth pipeline OK for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"required_routes_registered_{apiGroup}", entity,
                $"Required routes registered for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"db_access_ok_{apiGroup}", entity,
                $"DB access OK for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"secrets_resolution_ok_{apiGroup}", entity,
                $"Secrets resolution OK for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"correlation_ids_working_{apiGroup}", entity,
                $"Correlation IDs working for {apiGroup} API", false));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"authorization_policies_attached_{apiGroup}", entity,
                $"Authorization policies attached for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"openapi_generation_ok_{apiGroup}", entity,
                $"OpenAPI generation OK for {apiGroup} API", false));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"no_startup_exceptions_{apiGroup}", entity,
                $"No startup exceptions for {apiGroup} API", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"telemetry_emitted_{apiGroup}", entity,
                $"Telemetry emitted for {apiGroup} API", false));
        }

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("API readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
