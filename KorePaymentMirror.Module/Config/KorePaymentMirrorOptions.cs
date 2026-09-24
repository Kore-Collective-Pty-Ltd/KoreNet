namespace KorePaymentMirror.Module.Config;

/// <summary>
/// Bind root: <c>KorePaymentMirror</c> in appsettings.json.
/// </summary>
public class KorePaymentMirrorOptions
{
    public string Chain { get; set; } = "korechain";
    public int ChainId { get; set; } = 7777;
    public string RpcUrl { get; set; } = string.Empty;
    public string ContractAddress { get; set; } = string.Empty;
    public string KoreStableAddress { get; set; } = string.Empty;
    public string MasterWalletReceiptAddress { get; set; } = string.Empty;
    public string OrchestratorPrivateKey { get; set; } = string.Empty;

    public KmaOptions Kma { get; set; } = new();
    public CryptoHostOptions CryptoHost { get; set; } = new();
    public BenjiipOptions Benjiip { get; set; } = new();
    public FlashLoanOptions FlashLoan { get; set; } = new();
    public FlashMintOptions FlashMint { get; set; } = new();
    public CitibankInfinityCreditLineOptions CitibankInfinityCreditLine { get; set; } = new();
    public SentinelOptions Sentinel { get; set; } = new();

    /// <summary>
    /// Per-rail mint toggle. Keyed by canonical rail name (e.g. <c>SARB_RTGS</c>,
    /// <c>BANKSERV_EFT</c>, <c>RTC</c>, <c>PAYSHAP</c>, <c>SWIFT_MT103</c>,
    /// <c>SWIFT_MT202</c>, <c>WISE</c>, <c>VX</c>, <c>JPM</c>, <c>HSBC</c>,
    /// <c>CITI</c>, <c>KOREVAULT_EGRESS</c>, <c>KORENOW</c>, <c>KOREBRIDGE</c>,
    /// <c>ATOMICSWAP</c>). When a rail is missing from this map the mint listener
    /// falls back to <see cref="RailToggleDefault"/>. v1.1 ships defaulting to
    /// <c>false</c> so ops must explicitly opt each rail in.
    /// </summary>
    public Dictionary<string, bool> RailToggles { get; set; } = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>
    /// Default mint-toggle value when a rail is not explicitly listed in
    /// <see cref="RailToggles"/>. v1.1 default is <c>false</c> (opt-in).
    /// </summary>
    public bool RailToggleDefault { get; set; } = false;
}

public class KmaOptions
{
    public string BaseUrl { get; set; } = "http://kma-module/";
    public bool DefaultWalletFallback { get; set; } = true;

    /// <summary>
    /// Enables HMAC-SHA256 request signing for the KMA superadmin channel.
    /// When true, the signing handler attaches X-KMA-API-KEY / X-KMA-TIMESTAMP /
    /// X-KMA-NONCE / X-KMA-SIGNATURE headers on every outbound request and aborts
    /// the call if credentials cannot be loaded (fail-closed).
    /// </summary>
    public bool SigningEnabled { get; set; } = true;

    /// <summary>
    /// Azure Key Vault URI hosting the KMA superadmin credentials. Defaults to
    /// the production KoreNet config vault (<c>koreconfigsa</c>).
    /// </summary>
    public string KeyVaultUri { get; set; } = "https://koreconfigsa.vault.azure.net";

    /// <summary>
    /// Azure Key Vault secret name holding the KMA superadmin API key. Follows
    /// the existing KoreNet naming pattern (<c>{SERVICE}-API-KEY</c>).
    /// Plaintext credentials must NEVER be placed in appsettings or env vars in
    /// production — populate Key Vault and reference by name.
    /// </summary>
    public string ApiKeySecretName { get; set; } = "KMA-API-KEY";

    /// <summary>
    /// Azure Key Vault secret name holding the KMA superadmin secret key
    /// (HMAC-SHA256 signing key). Follows the existing KoreNet naming pattern
    /// (<c>{SERVICE}-API-SECRET</c>).
    /// </summary>
    public string ApiSecretSecretName { get; set; } = "KMA-API-SECRET";

    /// <summary>
    /// Maximum allowed clock skew between the orchestrator and the KMA service
    /// when validating the signed timestamp window. Mirrored on the KMA side.
    /// </summary>
    public int SignatureClockSkewSeconds { get; set; } = 30;

    /// <summary>
    /// Optional environment-variable fallback for local development. Production
    /// deployments MUST leave these unset and rely on Key Vault. The fallback
    /// only takes effect when both env vars are present and Key Vault retrieval
    /// fails or is disabled.
    /// </summary>
    public string ApiKeyEnvVar { get; set; } = "KORENET_KMA_API_KEY";
    public string ApiSecretEnvVar { get; set; } = "KORENET_KMA_API_SECRET";
}

public class CryptoHostOptions
{
    public string BaseUrl { get; set; } = "http://cryptohost-service/";
    public List<string> VenuePriority { get; set; } = new() { "CryptoHost", "KoreExchange", "UniswapPrivate" };
}

public class BenjiipOptions
{
    public bool Enabled { get; set; } = true;
    public string BenjiTokenAddress { get; set; } = string.Empty;
    public string FranklinTempletonEndpoint { get; set; } = string.Empty;
    public string StandardCharteredCustodyAccount { get; set; } = string.Empty;
    public ProceedsSplit ProceedsSplit { get; set; } = new();
}

public class ProceedsSplit
{
    public decimal Benjii { get; set; } = 1.0m;
    public decimal TradingDesk { get; set; } = 0.0m;
}

public class FlashLoanOptions
{
    public string BaseUrl { get; set; } = "http://flashloan-module/";
    public int DefaultTtlSeconds { get; set; } = 900;
}

public class FlashMintOptions
{
    public string BaseUrl { get; set; } = "http://flashmint-module/";
    public int PerBlockCapBps { get; set; } = 1000;
}

public class CitibankInfinityCreditLineOptions
{
    public string AccountId { get; set; } = string.Empty;
    public decimal MaxDrawUsd { get; set; } = 0m;
    public bool Enabled { get; set; } = true;
}

public class SentinelOptions
{
    public string EnforcementMode { get; set; } = "ENFORCE";
}
