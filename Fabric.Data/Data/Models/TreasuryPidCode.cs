using System;
using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models
{
    public class TreasuryPidCode
    {
        [Key]
        public string Id { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string PidCode { get; set; } = string.Empty;

        [Required]
        [StringLength(50)]
        public string CodeType { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string Institution { get; set; } = string.Empty;

        [Required]
        [StringLength(100)]
        public string TreasuryOperation { get; set; } = string.Empty;

        public double AmountLimit { get; set; } = 500000000000.0;

        [Required]
        [StringLength(3)]
        public string Currency { get; set; } = "EUR";

        public bool IsActive { get; set; } = true;

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime LastModified { get; set; } = DateTime.UtcNow;

        [StringLength(100)]
        public string CreatedBy { get; set; } = string.Empty;

        public string AuditTrail { get; set; } = string.Empty;
    }
}
