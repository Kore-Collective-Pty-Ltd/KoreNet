using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("TreasuryTransfers")]
    public class TreasuryTransfer
    {
        [Key]
        [StringLength(50)]
        public string TransferId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string FromVaultId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string ToRecipientCode { get; set; } = string.Empty;

        [StringLength(50)]
        public string? ReservationId { get; set; }

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string TransferType { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "processing";

        [StringLength(100)]
        public string? Provider { get; set; }

        [StringLength(100)]
        public string? Method { get; set; }

        public string? DestinationDetails { get; set; }

        public string? Metadata { get; set; }

        [StringLength(200)]
        public string? ProviderReference { get; set; }

        [StringLength(1000)]
        public string? ErrorMessage { get; set; }

        [StringLength(200)]
        public string? WebhookUrl { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? CompletedAt { get; set; }

        [StringLength(100)]
        public string? InitiatedBy { get; set; }
    }
}
