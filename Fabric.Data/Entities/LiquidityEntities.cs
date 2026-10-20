using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Durable source registry for Liquidity.Oracle — replaces the static
/// ConcurrentDictionary seed registries in EvmWalletAdapter,
/// BridgeContractAdapter, MintCapAdapter, and KbtcReserveAdapter. Registered
/// wallet positions, bridge inventory, mint caps and KBTC reserves are
/// authoritative adapter input data and must survive pod restarts.
/// Keyed by (Source, LookupKey); the record payload is JSON.
/// </summary>
[Table("LiquiditySourceRegistries")]
public class LiquiditySourceRegistryEntity
{
    /// <summary>Adapter source name, e.g. "EvmWallet", "Bridge", "MintCap", "KbtcReserve".</summary>
    [Required][MaxLength(32)]
    public string Source { get; set; } = string.Empty;

    /// <summary>Registry lookup key, e.g. "{net}/{asset}" lower-case.</summary>
    [Required][MaxLength(128)]
    public string LookupKey { get; set; } = string.Empty;

    public string PayloadJson { get; set; } = "{}";

    public DateTime CreatedAtUtc { get; set; }
    public DateTime UpdatedAtUtc { get; set; }
}
