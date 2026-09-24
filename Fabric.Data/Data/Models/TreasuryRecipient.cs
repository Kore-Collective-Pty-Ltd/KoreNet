using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("TreasuryRecipients")]
    public class TreasuryRecipient
    {
        [Key]
        [StringLength(50)]
        public string RecipientId { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string RecipientCode { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string RecipientType { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string Name { get; set; } = string.Empty;

        [Required]
        [StringLength(200)]
        public string ExternalReference { get; set; } = string.Empty;

        [StringLength(100)]
        public string? Provider { get; set; }

        [StringLength(200)]
        public string? AccountIdentifier { get; set; }

        [StringLength(1000)]
        public string? Notes { get; set; }

        [StringLength(50)]
        public string KycStatus { get; set; } = "pending";

        [StringLength(50)]
        public string Status { get; set; } = "active";

        public string? Metadata { get; set; }

        [Required]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime? UpdatedAt { get; set; }

        [StringLength(100)]
        public string? CreatedBy { get; set; }
    }
}
