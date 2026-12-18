namespace KoreNet.API.Services.StandardBank;

public interface IStandardBankPortalCredentialsService
{
    Task<StandardBankPortalCredentialStatus> GetStatusAsync(CancellationToken cancellationToken = default);

    Task<StandardBankPortalCredentialStoreResult> StoreAsync(
        StandardBankPortalCredentialsStoreRequest request,
        string? operatorEmail,
        CancellationToken cancellationToken = default);
}

public sealed class StandardBankPortalCredentialsStoreRequest
{
    public string ClientId { get; set; } = string.Empty;
    public string ClientSecret { get; set; } = string.Empty;
    public string? ApiKey { get; set; }
    public string? BaseUrl { get; set; }

    /// <summary>Bank-issued application partner number (X-KoreNet-AP-Number).</summary>
    public string? ApNumber { get; set; }
    /// <summary>Trusted-topology reference emitted as X-KoreNet-Topology-Trust-Ref.</summary>
    public string? TopologyReference { get; set; }
    /// <summary>Cloudflare Access service-token client id (CF-Access-Client-Id).</summary>
    public string? CfAccessClientId { get; set; }
    /// <summary>Cloudflare Access service-token client secret (CF-Access-Client-Secret).</summary>
    public string? CfAccessClientSecret { get; set; }
    /// <summary>PEM client certificate (with private key) for mTLS edge auth.</summary>
    public string? ClientCertificatePem { get; set; }

    /// <summary>Target rail: "production" (default) or "sandbox".</summary>
    public string? Rail { get; set; }

    public string ConfirmationPhrase { get; set; } = string.Empty;
    public string? CorrelationId { get; set; }
}

public sealed class StandardBankPortalCredentialStatus
{
    // Production rail (legacy field names retained for backward compatibility).
    public bool ClientIdConfigured { get; init; }
    public bool ClientSecretConfigured { get; init; }
    public bool ApiKeyConfigured { get; init; }
    public bool BaseUrlConfigured { get; init; }
    public bool FullyConfigured => ClientIdConfigured && ClientSecretConfigured && ApiKeyConfigured;

    // Sandbox rail.
    public bool SandboxClientIdConfigured { get; init; }
    public bool SandboxClientSecretConfigured { get; init; }
    public bool SandboxApiKeyConfigured { get; init; }
    public bool SandboxBaseUrlConfigured { get; init; }
    public bool SandboxFullyConfigured =>
        SandboxClientIdConfigured && SandboxClientSecretConfigured && SandboxApiKeyConfigured;

    // H2H rail (Host-to-Host ISO 20022 / SWIFT dispatch).
    public bool H2HClientIdConfigured { get; init; }
    public bool H2HClientSecretConfigured { get; init; }
    public bool H2HApiKeyConfigured { get; init; }
    public bool H2HBaseUrlConfigured { get; init; }
    public bool H2HFullyConfigured =>
        H2HClientIdConfigured && H2HClientSecretConfigured && H2HApiKeyConfigured;

    /// <summary>True only when the production and sandbox rails have their credentials captured.</summary>
    public bool BothRailsConfigured => FullyConfigured && SandboxFullyConfigured;

    /// <summary>True only when ALL THREE rails have their credentials captured.</summary>
    public bool AllRailsConfigured => FullyConfigured && SandboxFullyConfigured && H2HFullyConfigured;

    public string KeyVaultName { get; init; } = "koreconfigsa";

    public string[] SecretNames { get; init; } =
        ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-CLIENT-SECRET", "STANDARD-BANK-API-KEY", "STANDARD-BANK-API-BASE-URL"];

    public string[] SandboxSecretNames { get; init; } =
    [
        "STANDARD-BANK-SANDBOX-CLIENT-ID",
        "STANDARD-BANK-SANDBOX-CLIENT-SECRET",
        "STANDARD-BANK-SANDBOX-API-KEY",
        "STANDARD-BANK-SANDBOX-API-BASE-URL",
    ];

    public string[] H2HSecretNames { get; init; } =
    [
        "STANDARD-BANK-H2H-CLIENT-ID",
        "STANDARD-BANK-H2H-CLIENT-SECRET",
        "STANDARD-BANK-H2H-API-KEY",
        "STANDARD-BANK-H2H-API-BASE-URL",
    ];
}

public sealed class StandardBankPortalCredentialStoreResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public string[] StoredSecretNames { get; init; } = [];
    public string Message { get; init; } = string.Empty;
    public StandardBankPortalCredentialStatus Status { get; init; } = new();
}
