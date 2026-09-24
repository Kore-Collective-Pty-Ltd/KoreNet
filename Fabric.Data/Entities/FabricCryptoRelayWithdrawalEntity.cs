using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

[Table("fabric_crypto_relay_withdrawals")]
public class FabricCryptoRelayWithdrawalEntity
{
    [Key]
    [Column("id")]
    public Guid Id { get; set; }

    [Required]
    [Column("idempotency_key")]
    [MaxLength(500)]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Column("tx_hash")]
    [MaxLength(255)]
    public string? TxHash { get; set; }

    [Required]
    [Column("symbol")]
    [MaxLength(20)]
    public string Symbol { get; set; } = string.Empty;

    [Column("amount")]
    public decimal Amount { get; set; }

    [Required]
    [Column("destination_address")]
    [MaxLength(255)]
    public string DestinationAddress { get; set; } = string.Empty;

    [Column("vault_id")]
    [MaxLength(100)]
    public string? VaultId { get; set; }

    [Column("network")]
    [MaxLength(50)]
    public string? Network { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "broadcast";

    [Column("confirmations")]
    public int Confirmations { get; set; }

    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }
}
