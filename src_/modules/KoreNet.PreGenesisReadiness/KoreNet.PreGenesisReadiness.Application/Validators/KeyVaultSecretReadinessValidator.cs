using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Validators;

/// <summary>
/// Section 19 (Key Vault subset) — Key Vault / Secret Readiness.
/// </summary>
public sealed class KeyVaultSecretReadinessValidator : IReadinessValidator
{
    private readonly ILogger<KeyVaultSecretReadinessValidator> _logger;

    public ReadinessDomain Domain => ReadinessDomain.KeyVaultSecretReadiness;
    public int Order => 19;

    private static readonly string[] RequiredSecrets =
    {
        "PostgresConnectionString", "JwtSecret", "LickSigningKey",
        "ServiceBusConnectionString", "StorageAccountKey",
        "ApplicationInsightsKey", "RedisConnectionString",
        "EntraIdClientSecret", "WiseApiKey", "SwiftCredentials"
    };

    public KeyVaultSecretReadinessValidator(ILogger<KeyVaultSecretReadinessValidator> logger)
    {
        _logger = logger;
    }

    public async Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Executing Key Vault / secret readiness checks. RunId={RunId}", runId);

        var checks = new List<CheckResult>
        {
            DataBackedCheck.NotYetImplemented(
                "keyvault_accessible", "KeyVault/Access",
                "Key Vault is accessible via Managed Identity", true),

            DataBackedCheck.NotYetImplemented(
                "keyvault_rbac_valid", "KeyVault/RBAC",
                "Key Vault RBAC permissions are valid", true)
        };

        foreach (var secret in RequiredSecrets)
        {
            checks.Add(DataBackedCheck.NotYetImplemented(
                $"secret_present_{secret}", $"KeyVault/Secret/{secret}",
                $"Secret '{secret}' is present in Key Vault", true));

            checks.Add(DataBackedCheck.NotYetImplemented(
                $"secret_not_expired_{secret}", $"KeyVault/Secret/{secret}",
                $"Secret '{secret}' is not expired", true));
        }

        checks.Add(DataBackedCheck.NotYetImplemented(
                "no_hardcoded_secrets", "KeyVault/Hardcoded",
                "No hardcoded secrets detected in configuration", true));

        await Task.CompletedTask;

        var (classification, score) = ReadinessClassifier.Classify(checks);
        _logger.LogInformation("Key Vault readiness: {Classification}, Score={Score}", classification, score);

        return new DomainValidationResult(Domain, classification, checks, score);
    }

}
