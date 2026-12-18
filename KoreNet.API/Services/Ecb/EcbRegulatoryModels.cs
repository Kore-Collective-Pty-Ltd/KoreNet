namespace KoreNet.API.Services.Ecb;

public enum EcbEnvironment
{
    Production,
    Sandbox,
}

public static class EcbCredentialNames
{
    public static EcbEnvironment Parse(string? value) =>
        string.Equals(value?.Trim(), "sandbox", StringComparison.OrdinalIgnoreCase)
            ? EcbEnvironment.Sandbox
            : EcbEnvironment.Production;

    public static string Name(EcbEnvironment environment) =>
        environment == EcbEnvironment.Sandbox ? "sandbox" : "production";

    public static string Prefix(EcbEnvironment environment) =>
        environment == EcbEnvironment.Sandbox ? "ECB-SANDBOX" : "ECB";

    public static string[] SecretNames(EcbEnvironment environment)
    {
        var prefix = Prefix(environment);
        return
        [
            $"{prefix}-CLIENT-ID",
            $"{prefix}-CLIENT-SECRET",
            $"{prefix}-API-KEY",
            $"{prefix}-API-BASE-URL",
            $"{prefix}-AUTH-URL",
            $"{prefix}-SCOPE",
        ];
    }
}

public sealed class EcbCredentialStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string ApiKey { get; set; } = string.Empty;
    public string ApiBaseUrl { get; set; } = string.Empty;
    public string AuthUrl { get; set; } = string.Empty;
    public string Scope { get; set; } = string.Empty;
    public string Environment { get; set; } = "production";
    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class EcbCredentialStatus
{
    public bool ProductionConfigured { get; init; }
    public bool SandboxConfigured { get; init; }
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string RelationshipStatus { get; init; } = "PROPOSED_COLLABORATION_COUNTERPARTY";
    public bool FoundingPartnerClaimActive { get; init; }
}

public sealed class EcbCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string Environment { get; init; } = string.Empty;
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public EcbCredentialStatus Status { get; init; } = new();
}

public sealed class EcbRegulatorySubmissionRequest
{
    public string ReportType { get; set; } = string.Empty;
    public DateTime PeriodStartUtc { get; set; }
    public DateTime PeriodEndUtc { get; set; }
    public string EvidenceSha256 { get; set; } = string.Empty;
    public string EvidenceUri { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = string.Empty;
    public string Environment { get; set; } = "production";
    public string? IdempotencyKey { get; set; }
    public string? CorrelationId { get; set; }
}

public sealed class EcbRegulatorySubmissionResult
{
    public bool Success { get; init; }
    public bool Transmitted { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string Environment { get; init; } = string.Empty;
    public string? EcbSubmissionId { get; init; }
    public string? Status { get; init; }
    public string? Error { get; init; }
}

public sealed class EcbRegulatoryStatusResult
{
    public bool Success { get; init; }
    public string SubmissionId { get; init; } = string.Empty;
    public string Environment { get; init; } = string.Empty;
    public string? Status { get; init; }
    public string? Reason { get; init; }
    public string? Error { get; init; }
}

public sealed record EcbCredentialSnapshot(
    string? ClientId,
    string? ClientSecret,
    string? ApiKey,
    string? ApiBaseUrl,
    string? AuthUrl,
    string? Scope)
{
    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(ClientId)
        && !string.IsNullOrWhiteSpace(ClientSecret)
        && !string.IsNullOrWhiteSpace(ApiKey)
        && Uri.TryCreate(ApiBaseUrl, UriKind.Absolute, out _)
        && Uri.TryCreate(AuthUrl, UriKind.Absolute, out _)
        && !string.IsNullOrWhiteSpace(Scope);
}
