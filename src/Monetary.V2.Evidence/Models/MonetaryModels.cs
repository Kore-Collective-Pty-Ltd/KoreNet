namespace KoreNet.Monetary.V2.Evidence.Models;

/// <summary>Pool/liquidity health taxonomy. A deployed-but-empty pool is NEVER "liquid".</summary>
public static class EvidenceStatus
{
    public const string Deployed   = "DEPLOYED";
    public const string Unfunded   = "UNFUNDED";
    public const string Funded     = "FUNDED";
    public const string Trading    = "TRADING";
    public const string Reconciled = "RECONCILED";
    public const string Backed     = "BACKED";
    public const string Stale      = "STALE";
    public const string Frozen     = "FROZEN";
    public const string Error      = "ERROR";
}

public sealed record ChainConfig
{
    public required string Key { get; set; }
    public required string Name { get; set; }
    public long ChainId { get; set; }
    /// <summary>"evm" (JSON-RPC) or "cosmos" (LCD REST + CosmWasm). Default evm.</summary>
    public string ClientType { get; set; } = "evm";
    public required string RpcUrl { get; set; }
    /// <summary>Cosmos SDK LCD base URL (e.g. https://rest.amitis.network). Required when ClientType=cosmos.</summary>
    public string? RestUrl { get; set; }
    /// <summary>Optional start block for event-log scans (bridge/token Transfer mint-burn). Default: contract-age heuristic.</summary>
    public long? LogScanFromBlock { get; set; }
    /// <summary>Optional dedicated RPC for eth_getLogs (some providers restrict log range or 403 it). Falls back to RpcUrl.</summary>
    public string? LogRpcUrl { get; set; }
    /// <summary>Native bank denom for cosmos chains (e.g. "uamts").</summary>
    public string? NativeDenom { get; set; }
    public bool Enabled { get; set; } = true;
    public string Finality { get; set; } = "unknown";
    public string Role { get; set; } = "unknown";
    public string? UnverifiedNote { get; set; }
    public List<TokenConfig> Tokens { get; set; } = [];
    public List<PoolConfig> Pools { get; set; } = [];
    /// <summary>Addresses whose token balances are excluded from circulating supply (genesis reserves, protocol contracts, burn address).</summary>
    public List<NonCirculatingConfig> NonCirculating { get; set; } = [];
    public List<BackingSourceConfig> BackingSources { get; set; } = [];
    public string? MonetaryLayer { get; set; }
    public string? LockMintBridge { get; set; }
    public Dictionary<string, string> AuxContracts { get; set; } = new();
    public Dictionary<string, string> Holders { get; set; } = new();
    public List<string> MasterWallets { get; set; } = [];
}

/// <summary>Configured on-chain backing/reserve evidence source (e.g. a PoR aggregator contract).</summary>
public sealed record BackingSourceConfig
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    /// <summary>Optional CosmWasm smart-query JSON; defaults to latest_round probe.</summary>
    public string? QueryJson { get; set; }
    public string? Note { get; set; }
}

/// <summary>Configured exclusion from circulating supply: protocol/reserve/burn addresses.</summary>
public sealed record NonCirculatingConfig
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public string? Note { get; set; }
}

public sealed record TokenConfig
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public string? Symbol { get; set; }
    public int Decimals { get; set; } = 18;
    public bool InScope { get; set; } = true;
    public string? Note { get; set; }
}

public sealed record PoolConfig
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public required string Dex { get; set; }
    public string Kind { get; set; } = "private"; // private | uniswap-v3
    public bool InScope { get; set; } = true;
    public string? Note { get; set; }
    public string? Token0 { get; set; }
    public string? Token1 { get; set; }
    public int? FeeTier { get; set; }
    /// <summary>Cosmos wasm pools: JSON smart-query returning reserve fields (e.g. {"pool_state":{}}).</summary>
    public string? StateQuery { get; set; }
    /// <summary>Cosmos wasm pools: "TOKENKEY=jsonField,OTHERKEY=jsonField2" mapping reserve fields to token keys.</summary>
    public string? ReserveMap { get; set; }
}

public sealed record PolicyBands
{
    public int ObserveOnlyMaxBps { get; set; } = 100;
    public int AlertMaxBps { get; set; } = 200;
    public int RebalanceEligibleMaxBps { get; set; } = 500;
    public int CircuitBreakerAboveBps { get; set; } = 500;
}

public sealed record ChainEvidence
{
    public required string ChainKey { get; set; }
    public required string ChainName { get; set; }
    public long ConfiguredChainId { get; set; }
    public long? ObservedChainId { get; set; }
    public long? BlockNumber { get; set; }
    public DateTimeOffset AsOfTimestamp { get; set; } = DateTimeOffset.UtcNow;
    /// <summary>Non-EVM chain identifier text (e.g. cosmos chain_id "amitis-network"). Null for EVM.</summary>
    public string? ChainIdText { get; set; }
    public string Status { get; set; } = EvidenceStatus.Error;
    public string? Error { get; set; }
    public List<TokenEvidence> Tokens { get; set; } = [];
    public List<PoolEvidence> Pools { get; set; } = [];
    public MonetaryEvidence? Monetary { get; set; }
    public List<BridgeEvidence> Bridges { get; set; } = [];
    public List<BackingEvidence> Backings { get; set; } = [];
    /// <summary>Ownership/proxy/role probes for in-scope contracts (EVM chains).</summary>
    public List<ContractProbe> Probes { get; set; } = [];
    /// <summary>Native bank denom supplies (cosmos chains only): denom -> raw amount.</summary>
    public Dictionary<string, string> NativeDenoms { get; set; } = new();
    public Dictionary<string, string> ContractCode { get; set; } = new();
}

/// <summary>Live proof-of-reserve / backing evidence from an oracle or attestation contract.</summary>
public sealed record BackingEvidence
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public bool Deployed { get; set; }
    public string? Label { get; set; }
    public string? CodeId { get; set; }
    public string? QueryKind { get; set; }
    public string? LatestRoundId { get; set; }
    public string? ReserveAmount { get; set; }
    public string? RoundStatus { get; set; }
    public long? RoundBlockHeight { get; set; }
    public DateTimeOffset? RoundUpdatedAt { get; set; }
    public string? Error { get; set; }
}

public sealed record TokenEvidence
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public string? Symbol { get; set; }
    public int Decimals { get; set; }
    public bool InScope { get; set; }
    public bool Deployed { get; set; }
    public string? TotalSupply { get; set; }        // base units, integer string
    public string? TotalSupplyFormatted { get; set; }
    /// <summary>Mint/burn aggregates reconstructed from Transfer events (from=0x0 / to=0x0).</summary>
    public string? TransferMintCount { get; set; }
    public string? TransferMintTotal { get; set; }
    public string? TransferBurnCount { get; set; }
    public string? TransferBurnTotal { get; set; }
    public string? FirstMintTx { get; set; }
    public string? LastMintTx { get; set; }
    public string? ScanError { get; set; }
    public Dictionary<string, string> Balances { get; set; } = new(); // holderKey -> base units
    /// <summary>totalSupply minus balances held by configured nonCirculating addresses. Null when not computable.</summary>
    public string? CirculatingSupply { get; set; }
    public string? CirculatingSupplyFormatted { get; set; }
    /// <summary>nonCirculatingKey -> base units held by that exclusion address (per token).</summary>
    public Dictionary<string, string> NonCirculating { get; set; } = new();
}

/// <summary>Decoded bridge contract event used for cross-chain supply correlation.</summary>
public sealed record BridgeEventEvidence
{
    public required string Kind { get; set; }          // MintedFromLock | BurnForUnlock | AssetRegistered | AssetEnabled | SignerAdded | SignerRemoved | FederationThresholdSet | RoleGranted | RoleRevoked | Paused | Unpaused | Unknown
    public required string TxHash { get; set; }
    public required long BlockNumber { get; set; }
    public string? LockKey { get; set; }
    public string? OriginChainId { get; set; }
    public string? LockId { get; set; }
    public string? Wrapped { get; set; }
    public string? Recipient { get; set; }
    public string? Amount { get; set; }
    public string? AssetKey { get; set; }
    public string? OriginToken { get; set; }
    public string? Enabled { get; set; }
    public string? Signer { get; set; }
    public string? BurnId { get; set; }
    public string? Threshold { get; set; }
    public string? SignerCount { get; set; }
    public string? Role { get; set; }
    public string? Account { get; set; }
    public string? Sender { get; set; }
}

/// <summary>Ownership / proxy / role probe for a deployed contract.</summary>
public sealed record ContractProbe
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public string? Owner { get; set; }
    public string? Paused { get; set; }
    public string? Eip1967Implementation { get; set; }
    public string? Eip1967Admin { get; set; }
    public string? Eip1967Beacon { get; set; }
    /// <summary>roleName -> memberCount (AccessControl getRoleMemberCount).</summary>
    public Dictionary<string, string> RoleMemberCounts { get; set; } = new();
    /// <summary>roleName -> up to 10 member addresses (getRoleMember).</summary>
    public Dictionary<string, List<string>> RoleMembers { get; set; } = new();
}

public sealed record PoolEvidence
{
    public required string Key { get; set; }
    public required string Address { get; set; }
    public required string Dex { get; set; }
    public string Kind { get; set; } = "private";
    public bool InScope { get; set; }
    public string? Note { get; set; }
    public bool Deployed { get; set; }
    public string Status { get; set; } = EvidenceStatus.Error;
    public string? Token0 { get; set; }
    public string? Token1 { get; set; }
    public string? Reserve0 { get; set; }
    public string? Reserve1 { get; set; }
    public string? Reserve0Formatted { get; set; }
    public string? Reserve1Formatted { get; set; }
    public string? PoolPrice { get; set; }          // token1 per token0, decimal-adjusted
    public string? ReferencePrice { get; set; }
    public string? DeviationBps { get; set; }
    public string? LpOwnership { get; set; }
    public string? BlockNumber { get; set; }
    public string? Error { get; set; }
}

public sealed record MonetaryEvidence
{
    public required string Address { get; set; }
    public bool Deployed { get; set; }
    public bool Paused { get; set; }
    public string? M0SovereignReserves { get; set; }
    public string? M1Circulating { get; set; }
    public string? M1TotalMinted { get; set; }
    public string? M1TotalBurned { get; set; }
    public string? ReserveRatioBps { get; set; }
    public string? MintableHeadroom { get; set; }
    public string? ReserveCoverageBps { get; set; }
    public string? GenesisSeedComplete { get; set; }
    public string? AbiVariant { get; set; }
    // Legacy MonetaryLayerV2 (contracts/monetary) USD6 surface
    public string? TotalReserveUsd6 { get; set; }
    public string? FreeReserveUsd6 { get; set; }
    public string? OutstandingM1Usd6 { get; set; }
    public string? OutstandingM2Usd6 { get; set; }
    public string? CollateralizationBps { get; set; }
    public string? Error { get; set; }
}

public sealed record BridgeEvidence
{
    public required string ChainKey { get; set; }
    public required string BridgeAddress { get; set; }
    public bool Deployed { get; set; }
    public Dictionary<string, string> LockedBalances { get; set; } = new(); // tokenKey -> base units
    /// <summary>Decoded bridge events from eth_getLogs scan (empty when scan disabled/failed).</summary>
    public List<BridgeEventEvidence> Events { get; set; } = [];
    public string? ScanNote { get; set; }
}

public sealed record EvidenceEnvelope<T>
{
    public required string CorrelationId { get; set; }
    public DateTimeOffset AsOfTimestamp { get; set; } = DateTimeOffset.UtcNow;
    public string EvidenceSource { get; set; } = "monetary-v2-evidence";
    public string VerificationStatus { get; set; } = "LIVE_CHAIN_READ";
    public required T Data { get; set; }
}
