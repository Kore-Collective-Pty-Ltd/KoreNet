using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    public enum StagedTransactionState
    {
        Prepared = 0,
        Committed = 1,
        Aborted = 2
    }

    [Table("StagedTransactions")]
    public class StagedTransactionEntity
    {
        [Key]
        public Guid Id { get; set; }
        [Required]
        [MaxLength(128)]
        public string VaultId { get; set; } = string.Empty;
        [Required]
        [MaxLength(32)]
        public string Type { get; set; } = string.Empty;
        [Column(TypeName = "decimal(38,18)")]
        public decimal Amount { get; set; }
        [Required]
        [MaxLength(16)]
        public string Currency { get; set; } = string.Empty;
        [Required]
        public StagedTransactionState State { get; set; }
        public DateTimeOffset PreparedAt { get; set; }
        public DateTimeOffset? ExpiresAt { get; set; }
        [MaxLength(128)]
        public string? PreparedBy { get; set; }
        public string? ApprovalsJson { get; set; }
        public string? MetadataJson { get; set; }
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
