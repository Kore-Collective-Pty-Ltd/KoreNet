using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("TreasuryReservations")]
    public class TreasuryReservation
    {
        [Key]
        [StringLength(50)]
        public string ReservationId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [StringLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string Status { get; set; } = "pending";

        [Required]
        [StringLength(200)]
        public string Purpose { get; set; } = string.Empty;

        [StringLength(100)]
        public string? Reference { get; set; }

        public string? Metadata { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ReservedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [StringLength(100)]
        public string? InitiatedBy { get; set; }
    }
}
