using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data.Models
{
    [Table("credit_line_transactions")]
    public class CreditLineTransactionEntity
    {
        [Key]
        [Column("id")]
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

        [Column("credit_line_id")]
        [MaxLength(50)]
        [Required]
        public string CreditLineId { get; set; } = string.Empty;

        [Column("transaction_type")]
        [MaxLength(50)]
        [Required]
        public string TransactionType { get; set; } = string.Empty; // DRAW, REPAYMENT, ADJUSTMENT

        [Column("amount")]
        [Precision(28, 8)]
        public decimal Amount { get; set; }

        [Column("currency")]
        [MaxLength(10)]
        public string Currency { get; set; } = "USD";

        [Column("linked_transfer_id")]
        [MaxLength(100)]
        public string? LinkedTransferId { get; set; }

        [Column("linked_treasury_transfer_id")]
        public Guid? LinkedTreasuryTransferId { get; set; }

        [Column("description")]
        [MaxLength(500)]
        public string? Description { get; set; }

        [Column("status")]
        [MaxLength(50)]
        public string Status { get; set; } = "POSTED";

        [Column("created_at")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("posted_at")]
        public DateTime? PostedAt { get; set; }

        [Column("operation_kore_id")]
        [MaxLength(100)]
        public string? OperationKoreId { get; set; }

        [Column("uetr")]
        [MaxLength(100)]
        public string? Uetr { get; set; }

        [Column("audit_tags")]
        [MaxLength(500)]
        public string? AuditTags { get; set; }
    }
}
