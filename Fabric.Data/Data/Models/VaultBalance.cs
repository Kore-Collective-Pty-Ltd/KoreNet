using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    /// <summary>
    /// Tracks split available / reserved balance per vault.
    /// The row is the single source of truth for available funds and is
    /// locked via SELECT … FOR UPDATE inside every reservation transaction.
    ///
    /// Invariants (enforced by DB check constraint CK_VaultBalances_NonNegative):
    ///   AvailableBalance >= 0
    ///   ReservedBalance  >= 0
    /// </summary>
    [Table("VaultBalances")]
    public class VaultBalance
    {
        [Key]
        [MaxLength(50)]
        public string VaultId { get; set; } = string.Empty;

        [Required]
        [MaxLength(10)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal AvailableBalance { get; set; }

        [Required]
        [Column(TypeName = "decimal(18,2)")]
        public decimal ReservedBalance { get; set; }

        [Required]
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }
}
