using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Durable atomic-swap record. One row per swap attempt executed through
/// IBlockchainAtomicSwapService. The row is the source of truth for swap
/// lifecycle state: EXECUTING while the governed on-chain call is in flight,
/// then COMPLETED or FAILED. TransactionHash is only ever populated from a
/// real blockchain acknowledgement — never fabricated.
/// </summary>
[Table("AtomicSwapRecords")]
public class AtomicSwapRecordEntity
{
    /// <summary>Swap identifier issued by the service (ASWP-…).</summary>
    [Key][MaxLength(64)]
    public string SwapId { get; set; } = string.Empty;

    /// <summary>Asset given up in the swap (e.g. USDC, USDT, ETH).</summary>
    [Required][MaxLength(32)]
    public string GiveAsset { get; set; } = string.Empty;

    [Column(TypeName = "decimal(38,18)")]
    public decimal GiveAmount { get; set; }

    /// <summary>Asset requested in return.</summary>
    [Required][MaxLength(32)]
    public string ReceiveAsset { get; set; } = string.Empty;

    /// <summary>Source/initiator address reported by the caller, when supplied.</summary>
    [MaxLength(256)]
    public string? FromAddress { get; set; }

    [MaxLength(64)]
    public string? Network { get; set; }

    [MaxLength(128)]
    public string? CorrelationId { get; set; }

    /// <summary>EXECUTING | COMPLETED | FAILED</summary>
    [Required][MaxLength(32)]
    public string Status { get; set; } = "EXECUTING";

    /// <summary>Real on-chain transaction hash reported by the blockchain rail.</summary>
    [MaxLength(256)]
    public string? TransactionHash { get; set; }

    /// <summary>Failure detail when Status = FAILED.</summary>
    [MaxLength(2000)]
    public string? Error { get; set; }

    /// <summary>JSON detail payload returned to the caller (pair, amounts).</summary>
    public string? DetailsJson { get; set; }

    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAtUtc { get; set; }
}
