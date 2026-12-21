namespace KoreNet.Api.Client.Configuration;

public sealed class LickExtractionClientOptions
{
    public const string SectionName = "KoreNet:LickExtraction";

    public string BaseUrl { get; set; } = "https://api.korenet.cloud";
    public string ExtractionPath { get; set; } = "/api/transfer/lick-extraction";
    public string StatusPathTemplate { get; set; } = "/api/transfer/status/{0}";
    public string UsdtNetwork { get; set; } = "ERC20";

    /// <summary>Deutsche Bank institutional USDT treasury vault (config/vaults/kraken-vault-pairing.yaml).</summary>
    public string UsdtVaultId { get; set; } = "KORE-USDT-VAULT-20B-DEUTSCHE";

    public decimal UsdtExtractionAmount { get; set; } = 10_000m;

    public int UsdtDecimals { get; set; } = 6;

    public string ExtractionType { get; set; } = "USDT_LICK_SOVEREIGN";

    public string[] AuthorizedSigners { get; set; } = ["bryan-maiden", "general-benjii"];

    /// <summary>Default whitelist proof when env var is unset (kraken-vault-pairing pairing koreId).</summary>
    public string DefaultWhitelistProofId { get; set; } = "KORE-PAIR-KRAKEN-DEUTSCHE-001";

    /// <summary>After LICK gate, POST payout to this path (on-chain USDT ERC20).</summary>
    public bool EnableLiquidityBridgePayout { get; set; } = false;

    public string LiquidityBridgePayoutPath { get; set; } = "/api/transfer/liquidity-bridge-crypto-transfer";

    public string SourceBridge { get; set; } = "vale";

    public int MaxRetryAttempts { get; set; } = 3;
    public int RetryDelayMilliseconds { get; set; } = 1000;
    public int RequestTimeoutSeconds { get; set; } = 60;

    /// <summary>Locally configured payout whitelist entries (production may use DB/API-backed service).</summary>
    public List<LickExtractionWhitelistEntryOptions> WhitelistEntries { get; set; } = new();
}
