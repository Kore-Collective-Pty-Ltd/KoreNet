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
}

public class KmaOptions
{
    public string BaseUrl { get; set; } = "http://kma-module/";
    public bool DefaultWalletFallback { get; set; } = true;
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
