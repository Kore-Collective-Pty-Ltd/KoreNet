using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Data.Models
{
    [Table("CardVaultPairings")]
    public class CardVaultPairing
    {
        // ── Columns that exist in production DB ──

        [Key]
        [Column("Id", TypeName = "uuid")]
        public Guid Id { get; set; } = Guid.NewGuid();

        [Required]
        [Column("CardId")]
        public string CardId { get; set; }

        [Required]
        [Column("VaultId")]
        public string VaultId { get; set; }

        [Column("PairingType")]
        public string PairingType { get; set; }

        [Column("Status")]
        public string Status { get; set; } = "ACTIVE";

        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        // ── Convenience aliases (not mapped to DB columns) ──

        [NotMapped]
        public string PairingStatus
        {
            get => Status;
            set => Status = value;
        }

        [NotMapped]
        public bool IsPrimaryFunding { get; set; }

        [NotMapped]
        public DateTime PairedAt
        {
            get => CreatedAt;
            set => CreatedAt = value;
        }

        [NotMapped]
        public DateTime? DissolvedAt { get; set; }

        [NotMapped]
        public string DissolutionReason { get; set; }

        [NotMapped]
        public string AuditTrail { get; set; }
    }
}
